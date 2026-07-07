'''
ISMC Diamond Plus 伺服控制 - 直接SDO版本
'''

import time
import struct
import pysoem
from enum import Enum


class OPModes(Enum):
    PP = 1          # 轮廓位置模式
    PV = 3          # 轮廓速度模式
    HM = 6          # 回零模式


class Controlword(Enum):
    SHUTDOWN = 0x06
    SWITCH_ON = 0x07
    ENABLE_OPERATION = 0x0F
    FAULT_RESET = 0x80
    PP_START = 0x1F


class OPCmd(Enum):
    # 标准CiA402寄存器
    CONTROL_WORD = 0x6040     
    STATUS_WORD = 0x6041     
    TARGET_POSITION = 0x607A  
    ACT_POSITION = 0x6064    
    ACT_VELOCITY = 0x606C    
    OP_MODES = 0x6060         
    GET_OP_MODES = 0x6061    
    FAULT_CODE = 0x603F
    
    # 速度参数
    VELOCITY_PROFILE = 0x6081 
    VELOCITY_ACCE = 0x6083    
    VELOCITY_DECE = 0x6084    
    
    # ISMC厂商自定义寄存器
    CALIBRATE_ENABLE = 0x2101      # 手动零点校正使能标志


class SimpleServo:
    
    def __init__(self, nc_path: str, slave_idx: int = 0):
        self.nc_path = nc_path
        self.slave_idx = slave_idx
        self.master = None
        self.slave = None
        self.connected = False

    def connect(self) -> bool:
        """连接伺服"""
        try:
            self.master = pysoem.Master()
            self.master.open(self.nc_path)
            print(f"[OK] EtherCAT已打开")
            
            slave_count = self.master.config_init()
            if slave_count <= 0:
                raise Exception("未找到从站")
            print(f"[OK] 找到 {slave_count} 个从站")
            
            self.slave = self.master.slaves[self.slave_idx]
            self.master.config_map()
            
            if self.master.state_check(pysoem.SAFEOP_STATE, 50000) != pysoem.SAFEOP_STATE:
                raise Exception("无法进入SAFEOP")
            print("[OK] SAFEOP状态")
            
            self.master.state = pysoem.OP_STATE
            self.master.write_state()
            
            if self.master.state_check(pysoem.OP_STATE, 50000) != pysoem.OP_STATE:
                raise Exception("无法进入OP状态")
            
            print("[OK] OP状态，连接成功")
            self.connected = True
            return True
            
        except Exception as e:
            print(f"[ERROR] 连接失败: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.master:
            try:
                self.disable()
                self.master.state = pysoem.INIT_STATE
                self.master.write_state()
                self.master.close()
            except:
                pass
            self.connected = False
            print("[OK] 已断开连接")
    
    # ========== 底层SDO读写 ==========
    def _sdo_read(self, reg_addr: int, sub_index: int, fmt: str):
        """直接SDO读取"""
        data = self.slave.sdo_read(reg_addr, sub_index)
        return struct.unpack(fmt, data[:struct.calcsize(fmt)])[0]
    
    def _sdo_write(self, reg_addr: int, sub_index: int, data: bytes):
        """直接SDO写入"""
        self.slave.sdo_write(reg_addr, sub_index, data)
    
    # ========== 故障处理 ==========
    def clear_fault(self) -> bool:
        try:
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.FAULT_RESET.value))
            time.sleep(0.1)
            print("[OK] 故障已清除")
            return True
        except Exception as e:
            print(f"[ERROR] 清除故障失败: {e}")
            return False
    
    # ========== 角度校准 ==========
    def calibrate_angle(self, calibrate_current: int = 500, timeout: float = 15.0) -> bool:
        """
        角度校准/磁极校准
        calibrate_current: 校准电流幅值 (0x2105) = 该值/1000 * 额定电流
        """
        try:
            print("[INFO] 开始角度校准...")
            
            # 1. 下使能
            self.disable()
            time.sleep(0.1)
            
            # 2. 设置控制模式为0
            self._sdo_write(OPCmd.OP_MODES.value, 0, struct.pack("<B", 0))
            time.sleep(0.1)
            
            
            # 4. 触发校准
            self._sdo_write(OPCmd.CALIBRATE_ENABLE.value, 0, struct.pack('<H', 1))
            print("[INFO] 校准触发，等待...")
            
            # 5. 等待完成
            start_time = time.time()
            while time.time() - start_time < timeout:
                cal_status = self._sdo_read(OPCmd.CALIBRATE_ENABLE.value, 0, '<H')
                if cal_status == 0:
                    return True
                time.sleep(0.5)
            
            print("[ERROR] 校准超时")
            return False
            
        except Exception as e:
            print(f"[ERROR] 校准失败: {e}")
            return False
    
    # ========== 使能控制 ==========
    def enable(self) -> bool:
        try:
            status = self._sdo_read(OPCmd.STATUS_WORD.value, 0, "<H")
            if status & 0x08:
                self.clear_fault()
                time.sleep(0.1)
            
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.SHUTDOWN.value))
            time.sleep(0.05)
            
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.SWITCH_ON.value))
            time.sleep(0.05)
            
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.ENABLE_OPERATION.value))
            time.sleep(0.05)
            
            status = self._sdo_read(OPCmd.STATUS_WORD.value, 0, "<H")
            if status & 0x04:
                print("[OK] 使能成功")
                return True
            else:
                fault = self._sdo_read(OPCmd.FAULT_CODE.value, 0, "<H")
                print(f"[ERROR] 使能失败，故障码: 0x{fault:04X}")
                return False
                
        except Exception as e:
            print(f"[ERROR] 使能失败: {e}")
            return False
    
    def disable(self) -> bool:
        try:
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", 0x00))
            print("[OK] 已禁用")
            return True
        except Exception as e:
            print(f"[ERROR] 禁用失败: {e}")
            return False
    
    # ========== 模式设置 ==========
    def set_position_mode(self) -> bool:
        try:
            self.disable()
            time.sleep(0.05)
            
            self._sdo_write(OPCmd.OP_MODES.value, 0, struct.pack("<B", OPModes.PP.value))
            time.sleep(0.05)
            
            mode = self._sdo_read(OPCmd.GET_OP_MODES.value, 0, "<B")
            if mode == OPModes.PP.value:
                print("[OK] 位置模式")
                return True
            else:
                print(f"[ERROR] 模式失败: {mode}")
                return False
        except Exception as e:
            print(f"[ERROR] {e}")
            return False
    
    def set_speed_params(self, velocity: int = 50000, acc: int = 50000, dec: int = 50000):
        try:
            self._sdo_write(OPCmd.VELOCITY_PROFILE.value, 0, struct.pack("<I", abs(velocity)))
            self._sdo_write(OPCmd.VELOCITY_ACCE.value, 0, struct.pack("<I", abs(acc)))
            self._sdo_write(OPCmd.VELOCITY_DECE.value, 0, struct.pack("<I", abs(dec)))
            print(f"[OK] 速度={velocity}, 加速={acc}, 减速={dec}")
            return True
        except Exception as e:
            print(f"[ERROR] {e}")
            return False
    
    # ========== 位置移动 ==========
    def move_absolute(self, position: int, timeout: float = 5.0) -> bool:
        try:
            # 确保使能
            status = self._sdo_read(OPCmd.STATUS_WORD.value, 0, "<H")
            if not (status & 0x04):
                self.enable()
            
            # 确保位置模式
            mode = self._sdo_read(OPCmd.GET_OP_MODES.value, 0, "<B")
            if mode != OPModes.PP.value:
                self.set_position_mode()
                self.enable()
            
            # 当前与目标
            current_pos = self._sdo_read(OPCmd.ACT_POSITION.value, 0, "<i")
            if abs(current_pos - position) < 100:
                print(f"[INFO] 已在目标: {position}")
                return True
            
            # 写目标位置
            self._sdo_write(OPCmd.TARGET_POSITION.value, 0, struct.pack("<i", position))
            time.sleep(0.02)
            
            # 触发运动
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.ENABLE_OPERATION.value))
            time.sleep(0.02)
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.PP_START.value))
            
            # 等待完成
            start_time = time.time()
            last_pos = current_pos
            
            while time.time() - start_time < timeout:
                status = self._sdo_read(OPCmd.STATUS_WORD.value, 0, "<H")
                current_pos = self._sdo_read(OPCmd.ACT_POSITION.value, 0, "<i")
                
                if status & 0x0400 and abs(current_pos - position) < 100:
                    print(f"[OK] 完成: {current_pos}")
                    return True
                
                if abs(current_pos - last_pos) > 100:
                    print(f"[MOVING] {current_pos}")
                    last_pos = current_pos
                
                time.sleep(0.02)
            
            print(f"[ERROR] 超时")
            return False
        
        except Exception as e:
            print(f"[ERROR] 运动失败: {e}")
            return False
    
    def move_relative(self, delta: int, timeout: float = 5.0) -> bool:
        current_pos = self._sdo_read(OPCmd.ACT_POSITION.value, 0, "<i")
        return self.move_absolute(current_pos + delta, timeout)
    
    def stop(self) -> bool:
        try:
            self._sdo_write(OPCmd.CONTROL_WORD.value, 0, struct.pack("<H", Controlword.SWITCH_ON.value))
            print("[OK] 已停止")
            return True
        except:
            return False
    
    # ========== 状态读取 ==========
    def get_position(self) -> int:
        try:
            return self._sdo_read(OPCmd.ACT_POSITION.value, 0, "<i")
        except:
            return 0
    
    def get_velocity(self) -> int:
        try:
            return self._sdo_read(OPCmd.ACT_VELOCITY.value, 0, "<i")
        except:
            return 0
    
    def get_fault_code(self) -> int:
        try:
            return self._sdo_read(OPCmd.FAULT_CODE.value, 0, "<H")
        except:
            return 0


if __name__ == '__main__':
    nc_path = r'\Device\NPF_{62DA06B3-EE96-4CE4-8D44-AE93EB05E9B8}'
    
    servo = SimpleServo(nc_path, slave_idx=0)
    
    if servo.connect():
        print(f"当前位置: {servo.get_position()}")
        
        # 角度校准
        servo.calibrate_angle(calibrate_current=500, timeout=15)
        
        # 运动
        servo.set_speed_params(velocity=50000, acc=50000, dec=50000)
        servo.enable()
        servo.move_relative(10000)
        servo.move_relative(-10000)
        servo.disable()
        
        servo.disconnect()