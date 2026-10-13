import requests
import json

API_KEY = ""
MODEL_ID = ""
url = ""

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

# responses 正确body，删掉messages
body = {
    "model": MODEL_ID,
    "instructions": "你是豆包AI助手",
    "input": "你好"
}

res = requests.post(url, headers=headers, json=body)
print("状态码：", res.status_code)
if res.ok:
    ans = res.json()
    print("回复：", ans)
else:
    print("错误信息：", res.text)