import paho.mqtt.client as mqtt

def on_connect(client, userdata, flags, rc, properties=None):
    print("设备1 连接成功")
    client.subscribe("cmd")
    client.subscribe("cmd/device_1") 

def on_message(client, userdata, msg):
    print(f"设备1 收到: {msg.payload.decode()}")

# 指定 client_id = "device_1"
client = mqtt.Client(client_id="device_1", callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect("localhost", 1883, 60)
client.loop_forever()