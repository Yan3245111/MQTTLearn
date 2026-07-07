import asyncio
import websockets


async def test():
    url = "ws://localhost:8765"
    async with websockets.connect(url) as ws:
        await ws.send("hello server")
        response = await ws.recv()
        print(f"recv {response}")
        

asyncio.run(test())
