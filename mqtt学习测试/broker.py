from amqtt.broker import Broker
import asyncio

config = {
    "listeners": {
        "default": {
            "type": "tcp",
            "bind": "127.0.0.1:1883"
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