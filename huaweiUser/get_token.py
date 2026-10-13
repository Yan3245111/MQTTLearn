import requests
import json

# ========== 使用新IAM用户 ==========
USERNAME = "jinshanshan"              # ✅ 新IAM用户名
PASSWORD = "ng3fxGxSX6AZ$Vo0ZUgvP9"      # ✅ 新用户密码
DOMAIN_NAME = "hw_008613641052745_01" # ✅ 主账号名（不变）
PROJECT_NAME = "cn-north-4"
# ====================================

def get_token():
    url = f"https://iam.{PROJECT_NAME}.myhuaweicloud.com/v3/auth/tokens"
    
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
    
    print("=" * 50)
    print(f"用户名: {USERNAME}")
    print(f"域名: {DOMAIN_NAME}")
    print("=" * 50)
    
    response = requests.post(url, headers={"Content-Type": "application/json"}, json=payload)
    
    print(f"状态码: {response.status_code}")
    print(f"响应体: {response.text}")
    
    if response.status_code == 201:
        token = response.headers.get("X-Subject-Token")
        print("✅ Token获取成功！")
        return token
    else:
        print("❌ Token获取失败")
        return None

if __name__ == "__main__":
    token = get_token()