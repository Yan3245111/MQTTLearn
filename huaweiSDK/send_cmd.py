from huaweicloudsdkcore.auth.credentials import BasicCredentials, DerivedCredentials
from huaweicloudsdkcore.region.region import Region
from huaweicloudsdkiotda.v5 import IoTDAClient
from huaweicloudsdkiotda.v5.model import (
    ListDevicesRequest,
    CreateCommandRequest,
    DeviceCommandRequest,
    ShowDeviceShadowRequest
)
import json

# ========== 配置区 ==========
ACCESS_KEY = "HPUA0VMZOHZTLR8WMIEF"
SECRET_KEY = "I0H55dPtA1LgCWZ7Z34TWAsEkHSAMRh7JdUXXsNj"  # 替换为实际SK
PROJECT_ID = "0e0489bf9e80f5c92f16c00411c72936"
REGION_ID = "cn-north-4"
ENDPOINT = "8ca9164d98.st1.iotda-app.cn-north-4.myhuaweicloud.com"
# ============================

def create_iotda_client():
    """创建IoTDA客户端（标准版/企业版）"""
    region = Region(REGION_ID, ENDPOINT)
    
    credentials = BasicCredentials(ACCESS_KEY, SECRET_KEY, PROJECT_ID)
    # 标准版必须启用衍生算法
    credentials.with_derived_predicate(DerivedCredentials.get_default_derived_predicate())
    
    client = IoTDAClient.new_builder() \
        .with_credentials(credentials) \
        .with_region(region) \
        .build()
    
    print("✅ IoTDA客户端创建成功")
    return client


def list_devices(client):
    """查询设备列表"""
    try:
        request = ListDevicesRequest()
        request.limit = 50
        response = client.list_devices(request)
        
        print("\n" + "=" * 50)
        print("📱 设备列表")
        print("=" * 50)
        if response.devices:
            for idx, dev in enumerate(response.devices, 1):
                status_icon = "🟢" if dev.status == "ONLINE" else "🔴"
                print(f"{idx}. {dev.device_name} ({dev.device_id})")
                print(f"   状态: {status_icon} {dev.status}")
                print("-" * 40)
        else:
            print("📭 暂无设备")
        print("=" * 50)
        return response.devices
    except Exception as e:
        print(f"❌ 查询设备失败: {e}")
        return None


def send_command(client, device_id, command_name, service_id, params):
    """
    下发命令到设备
    
    Args:
        client: IoTDA客户端
        device_id: 设备ID
        command_name: 命令名称，如 "setReportingFrequency"
        service_id: 服务ID，如 "smokeDetector"
        params: 命令参数，如 {"value": 10}
    """
    try:
        request = CreateCommandRequest()
        request.device_id = device_id
        
        # 构造命令请求体
        request.body = DeviceCommandRequest(
            service_id=service_id,
            command_name=command_name,
            paras=params
        )
        
        response = client.create_command(request)
        print(f"\n📤 下发命令: {command_name}")
        print(f"   参数: {params}")
        print("✅ 命令下发成功")
        print(response)
        return response
    except Exception as e:
        print(f"❌ 命令下发失败: {e}")
        if hasattr(e, 'status_code'):
            print(f"状态码: {e.status_code}")
        if hasattr(e, 'error_code'):
            print(f"错误码: {e.error_code}")
        if hasattr(e, 'error_msg'):
            print(f"错误信息: {e.error_msg}")
        return None


def get_device_shadow(client, device_id):
    """查询设备影子"""
    try:
        request = ShowDeviceShadowRequest()
        request.device_id = device_id
        
        response = client.show_device_shadow(request)
        print("\n" + "=" * 50)
        print("📊 设备影子")
        print("=" * 50)
        print(response)
        print("=" * 50)
        return response
    except Exception as e:
        print(f"❌ 查询设备影子失败: {e}")
        return None


if __name__ == "__main__":
    # 创建客户端
    client = create_iotda_client()
    
    # 1. 查询设备列表
    devices = list_devices(client)
    
    # 2. 下发命令（替换为你的设备ID）
    target_device_id = "6a4e1e0b7f2e6c302f8323c5_esp32_001"
    
    send_command(
        client=client,
        device_id=target_device_id,
        command_name="setReportingFrequency",
        service_id="smokeDetector",
        params={"value": 10}
    )
    
    # 3. 查询设备影子确认
    get_device_shadow(client, target_device_id)