import requests
import json

API_KEY = ""
MODEL_ID = ""
# 使用chat接口地址
url = ""

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

body = {
    "model": MODEL_ID,
    "messages": [
        {"role": "system", "content": "你是豆包AI助手"},
        {"role": "user", "content": "你好"}
    ]
}

res = requests.post(url, headers=headers, json=body)
print("状态码：", res.status_code)
if res.ok:
    ans = res.json()["choices"][0]["message"]["content"]
    print("回复：", ans)
else:
    print("错误信息：", res.text)