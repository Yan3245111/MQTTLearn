import os
import requests
from huaweicloudsdkiotda.v5 import *
from huaweicloudsdkcore.region.region import Region
from huaweicloudsdkcore.auth.credentials import BasicCredentials
from huaweicloudsdkcore.auth.credentials import DerivedCredentials


class HuaWeiIoTSDK:
    
    # 密钥，要保密存储
    ak = "HPUA0VMZOHZTLR8WMIEF"
    sk = "I0H55dPtA1LgCWZ7Z34TWAsEkHSAMRh7JdUXXsNj"
    # 项目ID
    project_id = "0e0489bf9e80f5c92f16c00411c72936"
    # 实例ID
    instance_id = "858ddbce-e6bf-490f-bb4d-0d9c24187250"
    # region_id：如果是上海一，请填写"cn-east-3"；如果是北京四，请填写"cn-north-4"；如果是华南广州，请填写"cn-south-1"
    region_id = "cn-north-4"
    # endpoint：请在控制台的"总览"界面的"平台接入地址"中查看"应用侧"的https接入地址
    endpoint = "8ca9164d98.st1.iotda-app.cn-north-4.myhuaweicloud.com"
    
    def __init__(self):
        REGION = Region(self.region_id, self.endpoint)
        credentials = BasicCredentials(self.ak, self.sk, self.project_id)
        credentials.with_derived_predicate(DerivedCredentials.get_default_derived_predicate())
        self._client = IoTDAClient.new_builder() \
            .with_credentials(credentials) \
            .with_region(REGION) \
            .build()

    # 创建产品
    def create_product(self):
        try:
            request = CreateProductRequest()
            service_capabilities = [
                ServiceCapability(
                    service_id="deviceStatus",           # 服务ID，必填
                    service_type="esp32",                # 服务类型，必填
                    properties=[                         # 可以暂时为空列表，但不能不传
                        # 如果暂时不确定属性，可以留空，后续再更新
                    ],
                    # commands=[]  # 也可以留空
                    )
            ]
            # 指定实例ID（多实例必填）
            request.instance_id = self.instance_id
            request.body = AddProduct(
                name="ESPTest",
                device_type="esp32s3",
                protocol_type="MQTT",
                data_format="json",
                service_capabilities=service_capabilities
            )
            response = self._client.create_product(request)
            print(f"✅ 创建产品成功，Product ID: {response.product_id}")
            return response

        except requests.exceptions.RequestException as e:
            print(f"❌ 请求失败")
            print(f"状态码: {e.status_code}")
            print(f"错误码: {e.error_code}")
            print(f"错误详情: {e.error_msg}")
        except Exception as e:
            print(f"❌ 未知异常：{str(e)}")
            
    # 获取产品列表
    def get_list_products(self):
        try:
            request = ListProductsRequest()
            response = self._client.list_products(request)
            for product in response.products:
                print(f"产品名称: {product.name}, ID: {product.product_id}")
            return response
        except Exception as e:
            print(f"获取产品列表失败：状态码：{e.status_code}, 错误码：{e.error_code}, 错误详情：{e.error_msg}")
            
    def get_product(self, product_id=None):
        try:
            request = ShowProductRequest()
            if product_id is None:
                res = self.get_list_products()
                for porduct in res.products:
                    if porduct.name == "ESPTest":
                        product_id = porduct.product_id
            request.product_id = product_id
            response = self._client.show_product(request)
            print(f"查询单产品：{response.name} 产品信息：{response}")
            return response
        except Exception as e:
            print(e)
        
    def update_product(self, product_id=None):
        try:
            product = self.get_product()
            updated_services = [
                ServiceCapability(
                    service_id="deviceStatus",
                    service_type="esp32s3",
                    properties=[
                        ServiceProperty(
                            property_name="status",
                            data_type="int",
                            method="R",
                        ),
                        ServiceProperty(
                            property_name="temprature",
                            data_type="decimal",
                            method="R",
                            min=-300,
                            max=300,
                            step=0.5,
                            unit="°C"
                        ),
                    ],
                    commands=[
                        ServiceCommand(
                            command_name="ota_update",
                            paras=[],
                            responses=[],
                        )
                    ]
                )
            ]
            request = UpdateProductRequest()
            request.product_id = product_id if product_id is not None else product.product_id
            request.body = AddProduct(
                name = product.name,
                device_type = product.device_type,
                protocol_type = product.protocol_type,
                data_format = product.data_format,
                service_capabilities = updated_services,
            )
            response = self._client.update_product(request)
            print(f"当前服务数: {len(response.service_capabilities)}")
            return response
        except Exception as e:
            print(f"更新产品失败 错误码：{e.error_code}, 信息：{e.error_msg}")
    
    # 删除产品
    def delete_product(self, product_id=None):
        try:
            request = DeleteProductRequest()
            request.product_id = product_id if product_id is not None else self.get_product().product_id
            self._client.delete_product(request)
            print(f"产品 {product_id} 删除成功")
        except Exception as e:
            print(f"删除产品失败 错误码：{e.error_code}, 信息：{e.error_msg}")
            
    # 注册设备
    def register_device(self, product_id=None):
        product_id = product_id if product_id is not None else self.get_product().product_id
        try:
            request = AddDeviceRequest()
            request.body = AddDevice(
                product_id=product_id,
                name="ESP32_TEST_001",
                node_id="ESP32_TEST_003",  # 设备标识码，device_id=自动生成的+node_id
            )
            response = self._client.add_device(request)
            print(f"注册设备成功: {response}")
            return response
        except Exception as e:
            print(f"注册设备失败 {e}")
            
    def get_list_devices(self):
        try:
            request = ListDeviceRequest()
            response = self._client.list_devices(request)
            for device in response.devices:
                print(f"设备名称: {device.device_name}, ID: {device.device_id}, 状态: {device.status}")
            return response
        except Exception as e:
            print(f"获取设备列表失败 {e}")
            
    def update_device(self, device_id):
        try:
            request = UpdateDeviceRequest()
            request.device_id = device_id
            request.body = UpdateDevice(
                device_name = "ESP_TEST_001"
            )
            response = self._client.update_device(request)
            print(f"设备 {device_id} 更新成功")
            return response
        except Exception as e:
            print(f"更新设备失败 {e}")
            
    def delete_device(self, device_id):
        try:
            request = DeleteDeviceRequest()
            request.device_id = device_id
            self._client.delete_device(request)
            print(f"删除设备成功 {device_id}")
        except Exception as e:
            print(f"删除设备失败 {e}")
    
    # 随便发消息
    def send_device_message(self, device_id, message_content):
        try:
            request = CreateMessageRequest()
            request.device_id = device_id
            request.body = DeviceMessage(message=message_content)
            response = self._client.create_message(request)
            print(f"发送设备消息成功 {response}")
        except Exception as e:
            print(f"发送信息失败 {e}")
            
    def get_device_message(self, device_id):
        try:
            request = ListDeviceMessagesRequest()
            request.device_id = device_id
            response = self._client.list_device_messages(request)
            for msg in response.messages:
                print(f"消息ID: {msg.message_id}, 内容: {msg.message}, 状态: {msg.status}")
            return response
        except Exception as e:
            print(f"获取设备信息失败 {e}")
    
    # 先调用product查看service和command_id
    def send_device_command(self, device_id, service_id, command_name, params):
        try:
            request = CreateCommandRequest()
            request.device_id = device_id
            request.body = DeviceCommandRequest(
                service_id=service_id, 
                command_name=command_name,
                paras=params
            )
            response = self._client.create_command(request)
            print(f"发送命令失败 设备执行结果: {response}")
            return response
        except Exception as e:
            print(f"发送命令失败 {e}")
    
    def query_device_properties(self, device_id, service_id):
        try:
            request = ListPropertiesRequest()
            request.device_id = device_id
            request.service_id = service_id
            response = self._client.list_properties(request)
            print(f"设备返回的属性: {response}")
            return response
        except Exception as e:
            print(f"查询设备属性失败 {e}")
    

if __name__ == '__main__':
    sdk = HuaWeiIoTSDK()
    # sdk.create_product()
    # sdk.get_list_products()
    product = sdk.get_product()
    # sdk.update_product()
    # sdk.register_device()
    # sdk.get_list_devices()
    # sdk.update_device(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_003")
    # sdk.delete_device(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_001")
    # sdk.send_device_message(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_002", message_content="hello word")
    # sdk.get_device_message(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_002")
    # sdk.send_device_command(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_003", service_id="deviceStatus", 
    #                         command_name="ota_update", params={})
    sdk.query_device_properties(device_id="6a589f5a7f2e6c302f85b3dc_ESP32_TEST_003", service_id="deviceStatus")
    