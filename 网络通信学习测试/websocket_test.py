import asyncio
import websockets


'''
同步：主动条用recv，不调用收不到消息的是同步
异步：不用循环询问，有消息会主动推送
'''

async def echo(websocket):
    async for message in websocket:
        print(f"收到消息 {message}")
        await websocket.send(f"回显 {message}")
        

async def main():
    async with websockets.serve(echo, "localhost", 8765):
        print("websocket 服务器运行在本地")
        await asyncio.Future()
        

if __name__ == "__main__":
    asyncio.run(main())
