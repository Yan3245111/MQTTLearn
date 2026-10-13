from amqtt.broker import Broker
import asyncio

config = {
    "listeners": {
        "default": {
            "type": "tcp",
            "bind": "0.0.0.0:1883"  # 127.0.0.1是本地监听 0.0.0.0是监听所有
        }
    },
    "sys_interval": 10,
    "topic-check": {
        "enabled": False
    }
}

async def main():
    broker = Broker(config)
    await broker.start()
    await asyncio.Event().wait()  # 一直运行

asyncio.run(main())