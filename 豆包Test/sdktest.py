import os
from volcenginesdkarkruntime import Ark

# 填写你的密钥
API_KEY = ""
MODEL_EP_ID = ""

client = Ark(
    base_url="https://ark.cn-beijing.volces.com/api/v3",
    api_key=API_KEY
)

def simple_chat(user_msg: str):
    resp = client.chat.completions.create(
        model=MODEL_EP_ID,
        messages=[
            {"role": "system", "content": "你是豆包AI助手，简洁友好回答问题"},
            {"role": "user", "content": user_msg}
        ]
    )
    return resp.choices[0].message.content

if __name__ == "__main__":
    res = simple_chat("你好，简单介绍下自己")
    print(res)