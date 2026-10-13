import requests
import json

# ========== 配置区（使用新IAM用户） ==========
USERNAME = "jinshanshan"              # IAM子用户名
PASSWORD = "ng3fxGxSX6AZ$Vo0ZUgvP9"   # 子用户密码
DOMAIN_NAME = "hw_008613641052745_01" # 主账号名
PROJECT_NAME = "cn-north-4"           # 北京四
PROJECT_ID = "0e0489bf9e80f5c92f16c00411c72936"  # 在我的凭证里找到项目ID
ENDPOINT = "8ca9164d98.st1.iotda-app.cn-north-4.myhuaweicloud.com"  # 你的专属应用接入地址
# ===========================================

def get_iam_token():
    """获取IAM Token"""
    url = f"https://iam.{PROJECT_NAME}.myhuaweicloud.com/v3/auth/tokens"
    headers = {"Content-Type": "application/json"}
    
    payload = {
        "auth": {
            "identity": {
                "methods": ["password"],
                "password": {
                    "user": {
                        "name": USERNAME,
                        "password": PASSWORD,
                        "domain": {
                            "name": DOMAIN_NAME
                        }
                    }
                }
            },
            "scope": {
                "project": {
                    "name": PROJECT_NAME
                }
            }
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        if response.status_code == 201:
            token = response.headers.get("X-Subject-Token")
            print("✅ Token获取成功")
            return token
        else:
            print(f"❌ 获取Token失败: {response.text}")
            return None
    except Exception as e:
        print(f"❌ 请求异常: {e}")
        return None

def list_devices(token):
    """查询设备列表"""
    url = f"https://{ENDPOINT}/v5/iot/{PROJECT_ID}/devices?limit=50"
    headers = {
        "Content-Type": "application/json",
        "X-Auth-Token": token
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            devices = data.get("devices", [])
            
            print("\n" + "=" * 50)
            print("📱 设备列表")
            print("=" * 50)
            
            if devices:
                for idx, device in enumerate(devices, 1):
                    device_id = device.get('device_id', '')
                    device_name = device.get('device_name', '未命名')
                    status = device.get('status', 'UNKNOWN')
                    node_type = device.get('node_type', '')
                    
                    # 状态图标
                    status_icon = "🟢" if status == "ONLINE" else "🔴" if status == "OFFLINE" else "⚪"
                    
                    print(f"{idx}. 名称: {device_name}")
                    print(f"   设备ID: {device_id}")
                    print(f"   状态: {status_icon} {status}")
                    print(f"   类型: {node_type}")
                    print("-" * 40)
            else:
                print("📭 暂无设备")
            
            print("=" * 50)
            return devices
        else:
            print(f"❌ 查询设备失败: {response.status_code}")
            print(f"响应内容: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求异常: {e}")
        return None
    
    
def send_set_report_cmd(token, device_id, report_value):
    """
    下发指令 setReportingFrequency
    :param token: IAM鉴权token
    :param device_id: 目标设备唯一device_id
    :param report_value: 你要下发的参数值（数字/字符串）
    :return: 接口返回json
    """
    url = f"https://{ENDPOINT}/v5/iot/{PROJECT_ID}/devices/{device_id}/commands"
    headers = {
        "Content-Type": "application/json",
        "X-Auth-Token": token
    }

    # 华为云IoTDA 下发命令标准请求体格式
    cmd_body = {
        "service_id": "smokeDetector",    # 必须和你物模型服务ID一致
        "command_name": "setReportingFrequency",
        "paras": {
            "value": report_value
        }
    }

    try:
        resp = requests.post(url, headers=headers, json=cmd_body, timeout=15)
        print(f"\n📤 向设备 {device_id} 下发 setReportingFrequency = {report_value}")
        if resp.status_code in (200, 201):
            print("✅ 指令下发成功")
            print("接口返回:", json.dumps(resp.json(), indent=2, ensure_ascii=False))
            return resp.json()
        else:
            print(f"❌ 下发失败 HTTP码:{resp.status_code}")
            print("错误详情:", resp.text)
            return None
    except Exception as e:
        print(f"❌ 下发指令网络异常:{e}")
        return None

if __name__ == "__main__":
    # 1. 获取Token
    token = get_iam_token()
    
    if token:
        # 2. 查询设备列表
        devices = list_devices(token)
        target_device_id = "6a4e1e0b7f2e6c302f8323c5_ESP32_002"
        send_val = 10   # 上报周期10秒，可自行修改
        send_set_report_cmd(token, target_device_id, send_val)
    else:
        print("💥 无法获取Token，请检查配置")