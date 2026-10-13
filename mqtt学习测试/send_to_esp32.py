import paho.mqtt.client as mqtt
import time

# ============ 配置 ============
BROKER_IP = "192.168.0.8"  # 和 ESP32 中配置的 IP 一致
BROKER_PORT = 1883
TOPIC_TO_ESP32 = "/topic/test_sub"    # 发送到 ESP32 订阅的主题
TOPIC_FROM_ESP32 = "/topic/test_pub"  # 接收 ESP32 发布的主题
# ==============================

def on_connect(client, userdata, flags, rc, properties=None):
    print(f"✅ Windows 客户端连接成功")
    # 订阅 ESP32 发布的主题，以便接收消息
    client.subscribe(TOPIC_FROM_ESP32)
    print(f"📡 已订阅主题: {TOPIC_FROM_ESP32}")
    
    # 连接成功后立即发送一条消息到 ESP32
    client.publish(TOPIC_TO_ESP32, "Hello from Windows!")
    print(f"📤 已发送消息到 ESP32: Hello from Windows!")

def on_message(client, userdata, msg):
    print(f"📩 收到来自 ESP32 的消息 - 主题: {msg.topic}, 内容: {msg.payload.decode()}")

def on_publish(client, userdata, mid, reason_code, properties=None):
    print(f"✅ 消息 {mid} 发送成功")

def on_disconnect(client, userdata, rc, properties=None):
    print("🔌 已断开连接")

# 创建 MQTT 客户端
client = mqtt.Client(
    client_id="windows_publisher",
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2
)

# 注册回调函数
client.on_connect = on_connect
client.on_message = on_message
client.on_publish = on_publish
client.on_disconnect = on_disconnect

# 连接到 Broker
print(f"🔗 正在连接到 Broker: {BROKER_IP}:{BROKER_PORT}")
client.connect(BROKER_IP, BROKER_PORT, 60)

# 非阻塞模式启动
client.loop_start()

# 交互式发送消息
print("\n💬 交互模式 - 输入消息发送到 ESP32 (输入 'quit' 退出)")
print(f"📌 消息将发送到主题: {TOPIC_TO_ESP32}\n")

try:
    while True:
        msg = input("📝 请输入消息: ")
        if msg.lower() == 'quit':
            break
        if msg.strip():
            client.publish(TOPIC_TO_ESP32, msg)
            print(f"📤 已发送: {msg}")
        time.sleep(0.1)
finally:
    client.loop_stop()
    client.disconnect()
    print("👋 程序结束")