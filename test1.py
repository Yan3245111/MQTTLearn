"""
EtherCAT SDO 伺服控制 SDK
支持 PP 模式、PV 模式、异常检测、状态监控
"""

import pysoem
import time
import struct
import threading
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Callable, List, Tuple
from collections import deque


# ============================================================================
# 枚举定义
# ============================================================================

class OpMode(Enum):
    """操作模式 (0x6060)"""
    PP = 1          # 轮廓位置模式
    PV = 3          # 轮廓速度模式
    PT = 4          # 轮廓转矩模式
    HM = 6          # 回零模式
    CSP = 8         # 周期同步位置模式
    CSV = 9         # 周期同步速度模式
    CST = 10        # 周期同步转矩模式


class ControlWord(Enum):
    """控制字命令 (0x6040)"""
    SHUTDOWN = 0x06
    SWITCH_ON = 0x07
    ENABLE_OP = 0x0F
    DISABLE_VOLTAGE = 0x00
    QUICK_STOP = 0x02
    FAULT_RESET = 0x80
    
    # PP 模式专用
    PP_START = 0x1F        # 启动运动 (绝对位置)
    PP_START_REL = 0x3F    # 启动运动 (相对位置)


class StatusWord(Enum):
    """状态字标志位 (0x6041)"""
    READY_TO_SWITCH_ON = 0x0001
    SWITCHED_ON = 0x0002
    OPERATION_ENABLED = 0x0004
    FAULT = 0x0008
    VOLTAGE_ENABLED = 0x0010
    QUICK_STOP = 0x0020
    SWITCH_ON_DISABLED = 0x0040
    WARNING = 0x0080
    TARGET_REACHED = 0x0400
    INTERNAL_LIMIT = 0x0800
    HOMING_ATTAINED = 0x1000


class FaultCode(Enum):
    """故障代码 (CiA402 标准)"""
    NO_FAULT = 0x0000
    FAULT_BUS_OVER_CURRENT = 0x2230
    FAULT_U_PHASE_OVER_CURRENT = 0x2310
    FAULT_V_PHASE_OVER_CURRENT = 0x2311
    FAULT_HARDWARE_SHORT = 0x2320
    FAULT_UNDER_VOLTAGE = 0x3220
    FAULT_OVER_VOLTAGE = 0x3210
    FAULT_OVER_TEMP_ENV = 0x4110
    FAULT_OVER_TEMP_POWER = 0x4310
    FAULT_OVER_SPEED = 0x8482
    FAULT_SPEED_FOLLOWING = 0x8483
    FAULT_POS_FOLLOWING = 0x8611
    FAULT_ENCODER_CONNECT = 0x7380
    FAULT_ENCODER_CRC = 0x738A


# ============================================================================
# 数据类
# ============================================================================

@dataclass
class ServoStatus:
    """伺服状态"""
    enabled: bool = False
    fault: bool = False
    target_reached: bool = False
    homing_attained: bool = False
    warning: bool = False
    quick_stop: bool = False
    voltage_enabled: bool = False
    operation_mode: int = 0
    
    # 实时数据
    position: int = 0
    velocity: int = 0
    torque: int = 0
    
    # 错误信息
    fault_code: int = 0
    fault_msg: str = ""
    
    def to_dict(self):
        return {
            'enabled': self.enabled,
            'fault': self.fault,
            'target_reached': self.target_reached,
            'position': self.position,
            'velocity': self.velocity,
            'torque': self.torque,
            'fault_code': f"0x{self.fault_code:04X}" if self.fault_code else None
        }


@dataclass
class MotionParams:
    """运动参数"""
    velocity: int = 0      # 速度 (单位/秒)
    acceleration: int = 0  # 加速度 (单位/秒平方)
    deceleration: int = 0  # 减速度 (单位/秒平方)
    jerk: int = 0          # 加加速度 (S曲线)


@dataclass
class LimitParams:
    """限制参数"""
    max_velocity: int = 0        # 最大速度
    max_acceleration: int = 0    # 最大加速度
    max_deceleration: int = 0    # 最大减速度
    max_current: int = 0         # 最大电流 (mA)
    position_following_error: int = 0  # 位置跟随误差限制
    velocity_following_error: int = 0  # 速度跟随误差限制


# ============================================================================
# 异常类
# ============================================================================

class ServoException(Exception):
    """伺服异常基类"""
    pass


class ServoFaultException(ServoException):
    """伺服故障异常"""
    def __init__(self, fault_code: int, fault_msg: str):
        self.fault_code = fault_code
        self.fault_msg = fault_msg
        super().__init__(f"伺服故障: 0x{fault_code:04X} - {fault_msg}")


class ServoTimeoutException(ServoException):
    """超时异常"""
    pass


class ServoCommunicationException(ServoException):
    """通信异常"""
    pass


# ============================================================================
# 主 SDK 类
# ============================================================================

class EtherCATServoSDK:
    """
    EtherCAT 伺服控制 SDK
    提供完整的 SDO 控制接口、异常检测、状态监控
    """
    
    # SDO 超时设置（秒）
    SDO_TIMEOUT = 0.5
    
    def __init__(self, nic_path: str, slave_idx: int = 0):
        """
        初始化 SDK
        
        Args:
            nic_path: 网卡路径，如 r'\\Device\\NPF_{...}'
            slave_idx: 从站索引，默认 0
        """
        self.nic_path = nic_path
        self.slave_idx = slave_idx
        self.master = None
        self.slave = None
        self._connected = False
        
        # 状态缓存
        self._status_cache = ServoStatus()
        self._last_status_time = 0
        self._status_cache_ttl = 0.05  # 50ms 缓存
        
        # 运动监控线程
        self._monitor_thread = None
        self._monitor_running = False
        self._motion_callbacks: List[Callable] = []
        
        # 错误回调
        self._error_callback: Optional[Callable] = None
        
        # 运动参数缓存
        self._current_motion: Optional[dict] = None
        
    def connect(self) -> bool:
        """连接伺服驱动器"""
        try:
            self.master = pysoem.Master()
            self.master.open(self.nic_path)
            print(f"✅ EtherCAT Master 已打开: {self.nic_path}")
            
            # 初始化配置
            slave_count = self.master.config_init()
            if slave_count <= 0:
                raise ServoCommunicationException("未检测到从站设备")
            
            if self.slave_idx >= slave_count:
                raise ServoCommunicationException(f"从站索引 {self.slave_idx} 超出范围 (共 {slave_count} 个)")
            
            self.slave = self.master.slaves[self.slave_idx]
            print(f"✅ 检测到从站: {self.slave.name}")
            
            # 配置 PDO 映射
            self.master.config_map()
            
            # 切换到 OP 状态
            self.master.state = pysoem.OP_STATE
            self.master.write_state()
            time.sleep(0.5)
            
            # 验证状态
            self.master.read_state()
            if self.master.state != pysoem.OP_STATE:
                print(f"⚠️ 主站状态: {self.master.state}，期望 OP")
            
            self._connected = True
            
            # 启动状态监控线程
            self._start_monitor()
            
            return True
            
        except Exception as e:
            self._connected = False
            raise ServoCommunicationException(f"连接失败: {e}")
    
    def disconnect(self):
        """断开连接"""
        self._stop_monitor()
        
        if self.master:
            try:
                # 尝试禁用伺服
                if self._connected:
                    self.disable()
                self.master.state = pysoem.INIT_STATE
                self.master.write_state()
                self.master.close()
            except:
                pass
            self.master = None
        
        self._connected = False
        print("✅ 已断开连接")
    
    def _sdo_read(self, index: int, subindex: int, fmt: str, timeout: float = None) -> any:
        """
        SDO 读取（带超时和重试）
        
        Args:
            index: 对象字典索引
            subindex: 子索引
            fmt: struct 格式字符串，如 '<H', '<i', '<B'
            timeout: 超时时间（秒）
        
        Returns:
            解析后的数据
        """
        if not self._connected:
            raise ServoCommunicationException("未连接到伺服")
        
        timeout = timeout or self.SDO_TIMEOUT
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                data = self.slave.sdo_read(index, subindex)
                if data:
                    return struct.unpack(fmt, data[:struct.calcsize(fmt)])[0]
            except Exception as e:
                if time.time() - start >= timeout:
                    raise ServoTimeoutException(f"SDO 读取超时 (0x{index:04X}:{subindex}): {e}")
                time.sleep(0.01)
        
        raise ServoTimeoutException(f"SDO 读取超时 (0x{index:04X}:{subindex})")
    
    def _sdo_write(self, index: int, subindex: int, data: bytes, timeout: float = None) -> bool:
        """
        SDO 写入（带超时和重试）
        
        Args:
            index: 对象字典索引
            subindex: 子索引
            data: 要写入的数据
            timeout: 超时时间（秒）
        
        Returns:
            是否成功
        """
        if not self._connected:
            raise ServoCommunicationException("未连接到伺服")
        
        timeout = timeout or self.SDO_TIMEOUT
        start = time.time()
        last_error = None
        
        while time.time() - start < timeout:
            try:
                self.slave.sdo_write(index, subindex, data)
                return True
            except Exception as e:
                last_error = e
                if time.time() - start >= timeout:
                    break
                time.sleep(0.01)
        
        raise ServoTimeoutException(f"SDO 写入超时 (0x{index:04X}:{subindex}): {last_error}")
    
    def set_error_callback(self, callback: Callable[[ServoStatus], None]):
        """设置错误回调函数"""
        self._error_callback = callback
    
    def _start_monitor(self):
        """启动状态监控线程"""
        if self._monitor_thread and self._monitor_thread.is_alive():
            return
        
        self._monitor_running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
    
    def _stop_monitor(self):
        """停止状态监控线程"""
        self._monitor_running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=1.0)
    
    def _monitor_loop(self):
        """状态监控循环"""
        while self._monitor_running:
            try:
                # 更新状态缓存
                self.refresh_status()
                
                # 检查故障
                if self._status_cache.fault and self._error_callback:
                    self._error_callback(self._status_cache)
                
                # 检查运动状态回调
                if self._current_motion:
                    self._check_motion_status()
                
                time.sleep(0.02)  # 50Hz 监控频率
            except Exception as e:
                print(f"监控线程错误: {e}")
                time.sleep(0.1)
    
    def _check_motion_status(self):
        """检查运动状态"""
        if not self._current_motion:
            return
        
        motion = self._current_motion
        status = self._status_cache
        
        # 检查完成
        if status.target_reached:
            if motion.get('callback'):
                motion['callback'](True, status.position)
            self._current_motion = None
            return
        
        # 检查超时
        if time.time() - motion.get('start_time', 0) > motion.get('timeout', 10):
            if motion.get('callback'):
                motion['callback'](False, status.position)
            self._current_motion = None
            raise ServoTimeoutException("运动超时")
        
        # 检查跟随误差
        if 'target_pos' in motion:
            following_error = abs(status.position - motion['target_pos'])
            if following_error > 5000:  # 5圈误差
                if motion.get('callback'):
                    motion['callback'](False, status.position)
                self._current_motion = None
                raise ServoFaultException(0x8611, f"位置跟随误差过大: {following_error}")
    
    def refresh_status(self) -> ServoStatus:
        """
        刷新伺服状态
        
        Returns:
            ServoStatus: 当前状态
        """
        # 检查缓存
        now = time.time()
        if now - self._last_status_time < self._status_cache_ttl:
            return self._status_cache
        
        try:
            # 读取状态字 (0x6041)
            status_word = self._sdo_read(0x6041, 0, '<H')
            
            # 解析状态字
            self._status_cache = ServoStatus(
                enabled=(status_word & 0x04) != 0,
                fault=(status_word & 0x08) != 0,
                target_reached=(status_word & 0x0400) != 0,
                homing_attained=(status_word & 0x1000) != 0,
                warning=(status_word & 0x80) != 0,
                quick_stop=(status_word & 0x20) != 0,
                voltage_enabled=(status_word & 0x10) != 0,
            )
            
            # 读取实际位置 (0x6064)
            self._status_cache.position = self._sdo_read(0x6064, 0, '<i')
            
            # 读取实际速度 (0x606C)
            self._status_cache.velocity = self._sdo_read(0x606C, 0, '<i')
            
            # 读取实际转矩 (0x6077) - 可选
            try:
                self._status_cache.torque = self._sdo_read(0x6077, 0, '<H')
            except:
                pass
            
            # 读取操作模式 (0x6061)
            self._status_cache.operation_mode = self._sdo_read(0x6061, 0, '<B')
            
            # 如果有故障，读取故障码 (0x603F)
            if self._status_cache.fault:
                try:
                    fault_code = self._sdo_read(0x603F, 0, '<H')
                    self._status_cache.fault_code = fault_code
                    self._status_cache.fault_msg = self._get_fault_message(fault_code)
                except:
                    pass
            
            self._last_status_time = now
            
        except ServoTimeoutException as e:
            print(f"状态刷新超时: {e}")
        except Exception as e:
            print(f"状态刷新错误: {e}")
        
        return self._status_cache
    
    def _get_fault_message(self, fault_code: int) -> str:
        """获取故障描述"""
        fault_messages = {
            0x2230: "母线过流",
            0x2310: "U相过流",
            0x2311: "V相过流",
            0x2320: "硬件短路",
            0x3220: "伺服欠压",
            0x3210: "伺服过压",
            0x4110: "环境过温",
            0x4310: "功率模块过温",
            0x8482: "超过最大转速",
            0x8483: "速度跟踪误差过大",
            0x8611: "位置偏差过大",
            0x7380: "编码器连接错误",
            0x738A: "编码器通信CRC错误",
            0x8900: "I2T保护",
            0x8901: "未校准使能运行",
        }
        return fault_messages.get(fault_code, f"未知故障 (0x{fault_code:04X})")
    
    def clear_fault(self) -> bool:
        """清除故障"""
        try:
            # 故障复位
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x80))
            time.sleep(0.1)
            
            # 验证故障已清除
            status = self.refresh_status()
            if not status.fault:
                print("✅ 故障已清除")
                return True
            else:
                print(f"⚠️ 故障清除失败，当前故障码: 0x{status.fault_code:04X}")
                return False
                
        except Exception as e:
            print(f"清除故障失败: {e}")
            return False
    
    def enable(self) -> bool:
        """使能伺服"""
        try:
            # 检查故障
            status = self.refresh_status()
            if status.fault:
                print("检测到故障，先清除故障...")
                self.clear_fault()
                time.sleep(0.2)
            
            # Shutdown
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x06))
            time.sleep(0.05)
            
            # Switch on
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x07))
            time.sleep(0.05)
            
            # Enable operation
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x0F))
            time.sleep(0.1)
            
            # 验证
            status = self.refresh_status()
            if status.enabled:
                print("✅ 伺服已使能")
                return True
            else:
                print(f"❌ 使能失败，状态字: 0x{self._sdo_read(0x6041, 0, '<H'):04X}")
                return False
                
        except Exception as e:
            print(f"使能失败: {e}")
            return False
    
    def disable(self) -> bool:
        """禁用伺服"""
        try:
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x00))
            time.sleep(0.05)
            print("✅ 伺服已禁用")
            return True
        except Exception as e:
            print(f"禁用失败: {e}")
            return False
    
    def set_mode(self, mode: OpMode) -> bool:
        """
        设置操作模式
        
        Args:
            mode: 操作模式 (OpMode.PP, OpMode.PV, OpMode.CSP 等)
        """
        try:
            # 先确保伺服不在使能状态（某些模式需要）
            current_status = self.refresh_status()
            if current_status.enabled:
                self.disable()
                time.sleep(0.1)
            
            self._sdo_write(0x6060, 0, struct.pack('<B', mode.value))
            time.sleep(0.05)
            
            # 验证
            actual_mode = self._sdo_read(0x6061, 0, '<B')
            if actual_mode == mode.value:
                print(f"✅ 操作模式已设置: {mode.name}")
                return True
            else:
                print(f"⚠️ 模式设置失败: 期望 {mode.value}, 实际 {actual_mode}")
                return False
                
        except Exception as e:
            print(f"设置模式失败: {e}")
            return False
    
    def set_pp_params(self, velocity: int, acceleration: int, deceleration: int) -> bool:
        """
        设置 PP 模式参数
        
        Args:
            velocity: 轮廓速度 (单位/秒)
            acceleration: 加速度 (单位/秒平方)
            deceleration: 减速度 (单位/秒平方)
        """
        try:
            self._sdo_write(0x6081, 0, struct.pack('<I', abs(velocity)))
            self._sdo_write(0x6083, 0, struct.pack('<I', abs(acceleration)))
            self._sdo_write(0x6084, 0, struct.pack('<I', abs(deceleration)))
            print(f"✅ PP 参数: 速度={velocity}, 加速={acceleration}, 减速={deceleration}")
            return True
        except Exception as e:
            print(f"设置 PP 参数失败: {e}")
            return False
    
    def set_pv_params(self, acceleration: int, deceleration: int) -> bool:
        """
        设置 PV 模式参数
        
        Args:
            acceleration: 加速度 (单位/秒平方)
            deceleration: 减速度 (单位/秒平方)
        """
        try:
            self._sdo_write(0x6083, 0, struct.pack('<I', abs(acceleration)))
            self._sdo_write(0x6084, 0, struct.pack('<I', abs(deceleration)))
            print(f"✅ PV 参数: 加速={acceleration}, 减速={deceleration}")
            return True
        except Exception as e:
            print(f"设置 PV 参数失败: {e}")
            return False
    
    def move_absolute(self, position: int, wait: bool = True, timeout: float = 10,
                      callback: Optional[Callable] = None) -> bool:
        """
        PP 模式绝对运动
        
        Args:
            position: 目标位置 (编码器单位)
            wait: 是否等待完成
            timeout: 超时时间（秒）
            callback: 完成回调函数 callback(success, final_position)
        """
        if wait and callback:
            raise ValueError("wait=True 时不能设置 callback，请使用异步模式")
        
        try:
            # 确保在 PP 模式
            self.set_mode(OpMode.PP)
            
            # 确保使能
            status = self.refresh_status()
            if not status.enabled:
                self.enable()
                time.sleep(0.1)
            
            # 设置目标位置
            self._sdo_write(0x607A, 0, struct.pack('<i', position))
            time.sleep(0.02)
            
            # 触发运动
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x0F))
            time.sleep(0.02)
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x1F))
            
            if wait:
                return self._wait_for_target(timeout)
            else:
                # 异步模式
                self._current_motion = {
                    'start_time': time.time(),
                    'timeout': timeout,
                    'target_pos': position,
                    'callback': callback,
                    'type': 'absolute'
                }
                return True
                
        except Exception as e:
            print(f"运动失败: {e}")
            if callback:
                callback(False, None)
            return False
    
    def move_relative(self, delta: int, wait: bool = True, timeout: float = 10,
                      callback: Optional[Callable] = None) -> bool:
        """
        PP 模式相对运动
        
        Args:
            delta: 相对位移 (编码器单位)
            wait: 是否等待完成
            timeout: 超时时间（秒）
            callback: 完成回调函数 callback(success, final_position)
        """
        current = self.get_position()
        return self.move_absolute(current + delta, wait, timeout, callback)
    
    def set_velocity(self, velocity: int, wait: bool = True) -> bool:
        """
        PV 模式速度控制
        
        Args:
            velocity: 目标速度 (单位/秒)
            wait: 是否等待速度稳定
        """
        try:
            # 确保在 PV 模式
            self.set_mode(OpMode.PV)
            
            # 确保使能
            status = self.refresh_status()
            if not status.enabled:
                self.enable()
                time.sleep(0.1)
            
            # 设置目标速度
            self._sdo_write(0x60FF, 0, struct.pack('<i', velocity))
            
            # 启动运动
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x0F))
            time.sleep(0.02)
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x1F))
            
            if wait:
                return self._wait_for_velocity_stable(velocity, timeout=2.0)
            return True
            
        except Exception as e:
            print(f"速度控制失败: {e}")
            return False
    
    def stop(self) -> bool:
        """停止运动"""
        try:
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x07))
            print("✅ 运动已停止")
            return True
        except Exception as e:
            print(f"停止失败: {e}")
            return False
    
    def _wait_for_target(self, timeout: float) -> bool:
        """等待目标到达"""
        start = time.time()
        last_pos = None
        
        while time.time() - start < timeout:
            status = self.refresh_status()
            
            if status.target_reached:
                print(f"✅ 运动完成，位置: {status.position}")
                return True
            
            # 显示进度
            if status.position != last_pos:
                print(f"   运动中... 位置={status.position}, 速度={status.velocity}")
                last_pos = status.position
            
            time.sleep(0.05)
        
        raise ServoTimeoutException(f"运动超时 ({timeout}秒)，最后位置: {self.get_position()}")
    
    def _wait_for_velocity_stable(self, target_velocity: int, timeout: float) -> bool:
        """等待速度稳定"""
        start = time.time()
        
        while time.time() - start < timeout:
            status = self.refresh_status()
            
            # 速度接近目标
            if abs(status.velocity - target_velocity) < abs(target_velocity) * 0.1:
                print(f"✅ 速度稳定: {status.velocity}")
                return True
            
            time.sleep(0.05)
        
        return True
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_position(self) -> int:
        """获取当前位置"""
        return self.refresh_status().position
    
    def get_velocity(self) -> int:
        """获取当前速度"""
        return self.refresh_status().velocity
    
    def get_torque(self) -> int:
        """获取当前转矩"""
        return self.refresh_status().torque
    
    def is_enabled(self) -> bool:
        """是否已使能"""
        return self.refresh_status().enabled
    
    def is_fault(self) -> bool:
        """是否有故障"""
        return self.refresh_status().fault
    
    def is_target_reached(self) -> bool:
        """目标是否到达"""
        return self.refresh_status().target_reached
    
    def get_fault_code(self) -> int:
        """获取故障码"""
        return self.refresh_status().fault_code
    
    def get_status_dict(self) -> dict:
        """获取状态字典"""
        return self.refresh_status().to_dict()
    
    def set_limits(self, limits: LimitParams) -> bool:
        """设置限制参数"""
        success = True
        try:
            if limits.max_velocity > 0:
                self._sdo_write(0x607F, 0, struct.pack('<I', limits.max_velocity))
            if limits.max_acceleration > 0:
                self._sdo_write(0x60C5, 0, struct.pack('<I', limits.max_acceleration))
            if limits.max_deceleration > 0:
                self._sdo_write(0x60C6, 0, struct.pack('<I', limits.max_deceleration))
            if limits.position_following_error > 0:
                self._sdo_write(0x6065, 0, struct.pack('<I', limits.position_following_error))
            if limits.velocity_following_error > 0:
                self._sdo_write(0x606F, 0, struct.pack('<H', limits.velocity_following_error))
            print("✅ 限制参数已设置")
        except Exception as e:
            print(f"设置限制参数失败: {e}")
            success = False
        return success
    
    def get_limits(self) -> LimitParams:
        """读取限制参数"""
        limits = LimitParams()
        try:
            limits.max_velocity = self._sdo_read(0x607F, 0, '<I')
            limits.max_acceleration = self._sdo_read(0x60C5, 0, '<I')
            limits.max_deceleration = self._sdo_read(0x60C6, 0, '<I')
            limits.position_following_error = self._sdo_read(0x6065, 0, '<I')
            limits.velocity_following_error = self._sdo_read(0x606F, 0, '<H')
        except:
            pass
        return limits
    
    def home(self, method=1, high_speed=50000, low_speed=10000, acc=1000, offset=0, timeout=30):
        """
        执行伺服归零 (Homing Mode)
        
        Args:
            method: 归零方式 (1-35)，常用:
                    1: 负限位+Z脉冲
                    2: 正限位+Z脉冲  
                    17: 负限位（无Z脉冲）
                    18: 正限位（无Z脉冲）
                    33: 负方向Z脉冲
                    34: 正方向Z脉冲
                    35: 当前位置为原点
            high_speed: 高速搜索速度 (units/s)
            low_speed: 低速定位速度 (units/s)
            acc: 加速度 (units/s²)
            offset: 原点偏移量 (units)
            timeout: 超时时间 (秒)
        
        Returns:
            bool: 归零是否成功
        """
        try:
            print(f"\n=== Starting Homing (method={method}) ===")
            
            # 1. 确保伺服使能
            if not self.is_enabled():
                print("Enabling servo first...")
                if not self.enable():
                    return False
            
            # 2. 切换到 Homing Mode
            print("Switching to Homing Mode...")
            self._sdo_write(0x6060, 0, struct.pack('<B', 6))
            time.sleep(0.05)
            
            # 验证模式
            actual_mode = self._sdo_read(0x6061, 0, '<B')
            if actual_mode != 6:
                print(f"Failed to switch to Homing Mode, current mode: {actual_mode}")
                return False
            print("  Homing Mode active")
            
            # 3. 配置归零参数
            print(f"Configuring homing params: method={method}, high_speed={high_speed}, low_speed={low_speed}")
            self._sdo_write(0x6098, 0, struct.pack('<H', method))     # 归零方式
            self._sdo_write(0x6099, 1, struct.pack('<I', high_speed)) # 高速
            self._sdo_write(0x6099, 2, struct.pack('<I', low_speed))  # 低速
            self._sdo_write(0x609A, 0, struct.pack('<I', acc))        # 加速度
            self._sdo_write(0x607C, 0, struct.pack('<i', offset))     # 原点偏移
            
            time.sleep(0.05)
            
            # 4. 启动归零 - 控制字: 0x0F -> 0x1F
            print("Starting homing...")
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x0F))
            time.sleep(0.02)
            self._sdo_write(0x6040, 0, struct.pack('<H', 0x1F))
            
            # 5. 等待归零完成
            start_time = time.time()
            last_pos = None
            
            while time.time() - start_time < timeout:
                status_word = self._sdo_read(0x6041, 0, '<H')
                current_pos = self._sdo_read(0x6064, 0, '<i')
                
                # 检查归零完成标志 (bit12 = Homing attained)
                if status_word & 0x1000:
                    print(f"✅ Homing completed! Position: {current_pos}")
                    return True
                
                # 检查归零失败 (bit13 = Homing error)
                if status_word & 0x2000:
                    print(f"❌ Homing error! Status: 0x{status_word:04X}")
                    return False
                
                # 显示进度
                if current_pos != last_pos:
                    print(f"  Homing... pos={current_pos}")
                    last_pos = current_pos
                
                time.sleep(0.05)
            
            print(f"❌ Homing timeout after {timeout}s")
            return False
            
        except Exception as e:
            print(f"Homing failed: {e}")
            return False


# ============================================================================
# 使用示例
# ============================================================================

def example_usage():
    """完整使用示例"""
    
    # 网卡路径（需要替换为实际路径）
    # 注意：使用 raw string (r"...") 避免转义问题
    nic_path = r'\Device\NPF_{62DA06B3-EE96-4CE4-8D44-AE93EB05E9B8}'
    
    # 创建 SDK 实例
    servo = EtherCATServoSDK(nic_path, slave_idx=0)
    
    # 错误回调
    def on_error(status):
        print(f"⚠️ 伺服故障: {status.fault_msg} (0x{status.fault_code:04X})")
    
    servo.set_error_callback(on_error)
    
    try:
        # 1. 连接
        print("="*60)
        print("1. 连接伺服")
        print("="*60)
        servo.connect()
        
        # 2. 读取初始状态
        print("\n" + "="*60)
        print("2. 读取初始状态")
        print("="*60)
        status = servo.refresh_status()
        print(f"   位置: {status.position}")
        print(f"   速度: {status.velocity}")
        print(f"   使能状态: {status.enabled}")
        print(f"   故障状态: {status.fault}")
        
        # 3. 设置限制参数
        print("\n" + "="*60)
        print("3. 设置限制参数")
        print("="*60)
        limits = LimitParams(
            max_velocity=50000,
            max_acceleration=50000,
            max_deceleration=50000,
            position_following_error=10000
        )
        servo.set_limits(limits)
        
        # 4. 使能
        print("\n" + "="*60)
        print("4. 使能伺服")
        print("="*60)
        servo.enable()
        
        # 5. 设置 PP 参数
        print("\n" + "="*60)
        print("5. 设置运动参数")
        print("="*60)
        servo.set_pp_params(
            velocity=50000,      # 500 单位/秒
            acceleration=50000,  # 200 单位/秒平方
            deceleration=50000   # 200 单位/秒平方
        )
        
        # 6. 相对运动
        print("\n" + "="*60)
        print("6. 执行相对运动")
        print("="*60)
        
        # 正向移动 1000 单位
        servo.move_relative(20000, wait=True)
        time.sleep(0.5)
        
        # 反向移动 500 单位
        servo.move_relative(-20000, wait=True)
        time.sleep(0.5)
        
        # 回到原点
        servo.move_absolute(0, wait=True)
        
        # 7. 速度模式测试
        print("\n" + "="*60)
        print("7. 速度模式测试")
        print("="*60)
        
        servo.set_mode(OpMode.PV)
        servo.set_pv_params(acceleration=300, deceleration=300)
        
        # 正向旋转 3 秒
        servo.set_velocity(300)
        time.sleep(3)
        
        # 停止
        servo.set_velocity(0)
        
        # 8. 最终状态
        print("\n" + "="*60)
        print("8. 最终状态")
        print("="*60)
        final_status = servo.get_status_dict()
        print(f"   {final_status}")
        
    except ServoFaultException as e:
        print(f"\n❌ 伺服故障: {e}")
        # 尝试清除故障
        servo.clear_fault()
    except ServoTimeoutException as e:
        print(f"\n❌ 超时: {e}")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 9. 断开连接
        print("\n" + "="*60)
        print("9. 断开连接")
        print("="*60)
        servo.disconnect()


def simple_test():
    """简单测试"""
    nic_path = r'\Device\NPF_{62DA06B3-EE96-4CE4-8D44-AE93EB05E9B8}'
    
    servo = EtherCATServoSDK(nic_path)
    
    try:
        servo.connect()
        
        # 获取状态
        status = servo.refresh_status()
        print(f"状态: {status.to_dict()}")
        
        # 使能
        servo.enable()
        
        # 设置参数并运动
        servo.set_pp_params(velocity=50000, acceleration=50000, deceleration=50000)
        servo.move_relative(20000, wait=True)
        servo.move_relative(-20000, wait=True)
        
        servo.disable()
        
    finally:
        servo.disconnect()
        
def simple_home():
    nic_path = r'\Device\NPF_{62DA06B3-EE96-4CE4-8D44-AE93EB05E9B8}'
    
    servo = EtherCATServoSDK(nic_path)
    
    try:
        servo.connect()
        
        # 获取状态
        status = servo.refresh_status()
        print(f"状态: {status.to_dict()}")
        
        # 使能
        servo.enable()
        
        # 设置参数并运动
        servo.home()
        
        servo.disable()
        
    finally:
        servo.disconnect()


if __name__ == "__main__":
    # 运行完整示例
    # example_usage()
    
    # 或运行简单测试
    simple_test()
    # 归零
    # simple_home()