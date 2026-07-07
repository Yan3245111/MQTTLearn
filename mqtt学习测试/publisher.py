import paho.mqtt.client as mqtt

def on_connect(client, userdata, flags, rc, properties=None):
    print("推送者 连接成功")
    client.publish("cmd", "hello")
    client.publish("cmd/device_1", "to device_1")

def on_message(client, userdata, msg):
    print(f"设备2 收到: {msg.payload.decode()}")

# 指定 client_id = "device_1"
client = mqtt.Client(client_id="device_2", callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect("localhost", 1883, 60)
client.loop_forever()