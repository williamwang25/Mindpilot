#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 大模型 API 客户端
调用华为 ModelArts API (DeepSeek / Qwen)
"""
import json
import base64
import requests
from typing import Optional

# 禁用 SSL 警告（ModelArts API）
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ModelArtsClient:
    """华为 ModelArts API 客户端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}'
        }
    
    def chat(self, 
             prompt: str, 
             system_prompt: str = "",
             model: str = "deepseek-v3.2-exp",
             api_url: str = "https://api.modelarts-maas.com/v2/chat/completions",
             enable_thinking: bool = False) -> str:
        """
        调用文本对话模型
        
        Args:
            prompt: 用户输入
            system_prompt: 系统提示词
            model: 模型名称
            api_url: API 地址
            enable_thinking: 是否启用深度思考模式（仅 DeepSeek）
            
        Returns:
            模型回复文本
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        data = {
            "model": model,
            "messages": messages
        }
        
        # DeepSeek 支持深度思考模式
        if "deepseek" in model.lower() and enable_thinking:
            data["chat_template_kwargs"] = {"thinking": True}
        
        try:
            response = requests.post(
                api_url, 
                headers=self.headers, 
                data=json.dumps(data), 
                verify=False,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                return f"API错误: {response.status_code} - {response.text}"
                
        except Exception as e:
            return f"请求失败: {str(e)}"
    
    def vision_chat(self,
                    prompt: str,
                    image_data: bytes,
                    image_format: str = "jpeg",
                    system_prompt: str = "",
                    model: str = "qwen2.5-vl-72b",
                    api_url: str = "https://api.modelarts-maas.com/v1/chat/completions") -> str:
        """
        调用图像理解模型
        
        Args:
            prompt: 用户问题
            image_data: 图像二进制数据
            image_format: 图像格式 (jpeg/png/webp)
            system_prompt: 系统提示词
            model: 模型名称
            api_url: API 地址
            
        Returns:
            模型回复文本
        """
        # 图像转 Base64
        base64_image = base64.b64encode(image_data).decode('utf-8')
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # 构建多模态消息
        user_content = [
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/{image_format};base64,{base64_image}"
                }
            }
        ]
        messages.append({"role": "user", "content": user_content})
        
        data = {
            "model": model,
            "messages": messages
        }
        
        try:
            response = requests.post(
                api_url,
                headers=self.headers,
                data=json.dumps(data),
                verify=False,
                timeout=60  # 图像处理需要更长超时
            )
            
            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                return f"API错误: {response.status_code} - {response.text}"
                
        except Exception as e:
            return f"请求失败: {str(e)}"
    
    def vision_chat_cv2(self,
                        prompt: str,
                        cv2_image,
                        system_prompt: str = "",
                        model: str = "qwen2.5-vl-72b",
                        api_url: str = "https://api.modelarts-maas.com/v1/chat/completions") -> str:
        """
        使用 OpenCV 图像调用图像理解模型
        
        Args:
            prompt: 用户问题
            cv2_image: OpenCV BGR 图像 (numpy array)
            system_prompt: 系统提示词
            model: 模型名称
            api_url: API 地址
            
        Returns:
            模型回复文本
        """
        import cv2
        
        # 编码为 JPEG
        _, buffer = cv2.imencode('.jpg', cv2_image)
        image_data = buffer.tobytes()
        
        return self.vision_chat(
            prompt=prompt,
            image_data=image_data,
            image_format="jpeg",
            system_prompt=system_prompt,
            model=model,
            api_url=api_url
        )


# 简单测试
if __name__ == "__main__":
    from mindpilot.config import MODELARTS_API_KEY, FIRST_AID_SYSTEM_PROMPT
    
    client = ModelArtsClient(MODELARTS_API_KEY)
    
    # 测试文本对话
    response = client.chat(
        prompt="你好，请简单介绍一下心肺复苏的步骤",
        system_prompt=FIRST_AID_SYSTEM_PROMPT,
        model="deepseek-v3.2-exp"
    )
    print("DeepSeek 回复:", response)
