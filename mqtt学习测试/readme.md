# paho写客户端 pip install paho
* 只能写客户端，客户端时订阅者和推送者，两个可以互相消息
* 还缺少一个中间broker做转接，但是paho无法写broker

# amqtt写broker pip install amqtt
* 可以当做broker 做客户端的转接中继

# 使用用例
* 先起broker，然后起subscriber（订阅）, 然后起publisher，订阅会收到消息
* 订阅只能收到自己订阅的消息，例如subscribe("cmd")，那就可以收到推送的cmd的相关消息，("cmd/device_1") 就只能收到cmd/device_1的