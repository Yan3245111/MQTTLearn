'''
http/https是请求式连接 只能客户端向服务器请求数据 服务器没办法主动推送

请求(Request): 客户端向服务器索要数据 GET获取数据 POST提交数据 URL 请求头和请求体
响应(Response): 服务器对请求的回复 状态码和响应体

GET: 获取数据
POST: 提交数据
PUT: 全局修改 覆盖
PATCH: 局部修改
DELETE: 删除数据
有代理会请求很慢或者失败
'''
import requests


url = "https://www.httpbin.org"

# verify=True 是默认选项，表示验证 SSL 证书，确保 HTTPS 安全连接
response = requests.get(url, verify=True)
if response.status_code == 200:
    print(response.text)
else:
    print(f"error state={response.status_code}")


# 正常url是不允许更改和删除的，需要权限，可以查看url支持什么方法
response1 = requests.options(url)
allow_header = response1.headers.get("Allow")
print(f"允许的方法：{allow_header}")
