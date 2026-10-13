import requests
import json
from datetime import datetime, timedelta, UTC

# ========== 配置区 ==========
USERNAME = "jinshanshan"
PASSWORD = "ng3fxGxSX6AZ$Vo0ZUgvP9"
DOMAIN_NAME = "hw_008613641052745_01"
PROJECT_NAME = "cn-north-4"
PROJECT_ID = "0e0489bf9e80f5c92f16c00411c72936"
ENDPOINT = "8ca9164d98.st1.iotda-app.cn-north-4.myhuaweicloud.com"
# ===========================

def get_iam_token():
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
                        "domain": {"name": DOMAIN_NAME}
                    }
                }
            },
            "scope": {"project": {"name": PROJECT_NAME}}
        }
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15)
        if resp.status_code == 201:
            token = resp.headers.get("X-Subject-Token")
            print("✅ Token获取成功")
            return token
        else:
            print(f"❌ Token失败: {resp.text}")
            return None
    except Exception as e:
        print(f"❌ Token请求异常: {e}")
        return None

def list_devices(token):
    url = f"https://{ENDPOINT}/v5/iot/{PROJECT_ID}/devices?limit=50"
    headers = {
        "Content-Type": "application/json",
        "X-Auth-Token": token
    }
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            devices = data.get("devices", [])
            print("\n" + "=" * 50)
            print("📱 设备列表")
            print("=" * 50)
            if devices:
                for idx, dev in enumerate(devices, 1):
                    did = dev.get("device_id", "")
                    dname = dev.get("device_name", "未命名")
                    stat = dev.get("status", "UNKNOWN")
                    ico = "🟢" if stat == "ONLINE" else "🔴" if stat == "OFFLINE" else "⚪"
                    print(f"{idx}. {dname}\n   DeviceID: {did}\n   状态: {ico} {stat}")
                    print("-" * 40)
            else:
                print("📭 无设备")
            print("=" * 50)
            return devices
        else:
            print(f"❌ 查设备列表失败 {resp.status_code} {resp.text}")
            return None
    except Exception as e:
        print(f"❌ 列表请求异常 {e}")
        return None

def send_set_report_cmd(token, device_id, report_value):
    """下发setReportingFrequency指令，超时拉长到30s"""
    url = f"https://{ENDPOINT}/v5/iot/{PROJECT_ID}/devices/{device_id}/commands"
    headers = {
        "Content-Type": "application/json",
        "X-Auth-Token": token
    }
    body = {
        "service_id": "smokeDetector",
        "command_name": "setReportingFrequency",
        "paras": {"value": report_value}
    }
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=30)
        print(f"\n📤 下发指令 setReportingFrequency = {report_value}")
        if resp.status_code in (200, 201):
            print("✅ 指令下发成功")
            print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
            return resp.json()
        else:
            print(f"❌ 下发失败 {resp.status_code} {resp.text}")
            return None
    except Exception as e:
        print(f"❌ 下发超时/网络异常: {e}")
        return None

def get_device_latest_property(token, device_id):
    """查询设备影子（最新上报数据，你这条接口之前是正常的）"""
    url = f"https://{ENDPOINT}/v5/iot/{PROJECT_ID}/devices/{device_id}/shadow"
    headers = {"X-Auth-Token": token, "Content-Type": "application/json"}
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            print("\n===== 设备影子最新上报数据 =====")
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return data
        else:
            print(f"❌ 影子查询失败 {resp.status_code} {resp.text}")
            return None
    except Exception as e:
        print(f"❌ 影子接口异常 {e}")
        return None


if __name__ == "__main__":
    token = get_iam_token()
    if not token:
        exit()

    list_devices(token)
    target_did = "6a4e1e0b7f2e6c302f8323c5_esp32_001"

    # 1. 下发指令
    send_set_report_cmd(token, target_did, 10)
    # 2. 查最新影子数据
    get_device_latest_property(token, target_did)
