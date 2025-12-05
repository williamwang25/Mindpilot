#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 急救语音引导节点
功能：
1. 手动触发急救语音播报
2. 调用大模型 API 分析摄像头画面
3. 根据画面内容进行语音引导
"""
import os
import cv2
import queue
import rclpy
import threading
import time
import numpy as np
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import String, Bool
from std_srvs.srv import Trigger, Empty

from mindpilot.config import (
    MODELARTS_API_KEY,
    ALIYUN_API_KEY,
    ALIYUN_TTS_MODEL,
    DEFAULT_TEXT_MODEL,
    DEFAULT_TEXT_API_URL,
    DEFAULT_VL_MODEL,
    DEFAULT_VL_API_URL,
    FIRST_AID_SYSTEM_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    CAMERA_TOPIC
)
from mindpilot.llm_client import ModelArtsClient

# 尝试导入项目的 speech 模块
HAS_SPEECH = False
tts_instance = None
tts_model = ALIYUN_TTS_MODEL  # 阿里云 TTS 模型
voice_model = ''

try:
    import dashscope
    from speech import speech
    HAS_SPEECH = True
    # 设置阿里云 API Key
    dashscope.api_key = ALIYUN_API_KEY
    # 设置音量
    speech.set_volume(70)
except ImportError as e:
    print(f"[MindPilot] speech 模块导入失败: {e}，TTS 功能不可用")


class FirstAidGuideNode(Node):
    """
    急救语音引导节点
    - 订阅摄像头图像
    - 调用大模型分析场景
    - 语音播报急救指导
    """
    
    def __init__(self, name='first_aid_guide'):
        super().__init__(name)
        
        # 声明参数
        self.declare_parameter('camera_topic', CAMERA_TOPIC)
        self.declare_parameter('auto_guide', False)  # 是否自动引导
        self.declare_parameter('guide_interval', 10.0)  # 自动引导间隔（秒）
        
        camera_topic = self.get_parameter('camera_topic').value
        self.auto_guide = self.get_parameter('auto_guide').value
        self.guide_interval = self.get_parameter('guide_interval').value
        
        # 状态
        self.running = True
        self.is_guiding = False
        self.current_step = 0
        self.conversation_history = []
        
        # LLM 客户端
        self.llm_client = ModelArtsClient(MODELARTS_API_KEY)
        
        # 初始化 TTS
        self.tts_instance = None
        if HAS_SPEECH:
            try:
                # 使用阿里云 RealTimeTTS，音色更自然
                self.tts_instance = speech.RealTimeTTS(log=self.get_logger())
                self.get_logger().info('\033[1;32m[语音] 使用阿里云 TTS\033[0m')
            except Exception as e:
                self.get_logger().error(f'RealTimeTTS 初始化失败: {e}')
        else:
            self.get_logger().error('speech 模块未安装，TTS 不可用')
        
        # 图像处理
        self.bridge = CvBridge()
        self.image_queue = queue.Queue(maxsize=2)
        self.latest_frame = None
        
        # 急救步骤（预设）
        self.cpr_steps = [
            "第一步：确认环境安全，观察周围有无危险。",
            "第二步：轻拍患者肩膀，大声呼唤，确认意识。",
            "第三步：如无反应，请立即拨打120急救电话。",
            "第四步：让患者仰卧，头部后仰，打开气道。",
            "第五步：观察胸部起伏，判断是否有呼吸。",
            "第六步：如无呼吸，开始胸外按压，双手交叠，按压胸骨中下段。",
            "按压深度5到6厘米，频率每分钟100到120次。",
            "每按压30次，进行2次人工呼吸。",
            "持续进行心肺复苏，直到专业救援到达。"
        ]
        
        self.aed_steps = [
            "现在开始使用AED除颤仪。",
            "第一步：打开AED电源，按照语音提示操作。",
            "第二步：将电极片贴在患者裸露的胸部，一片在右锁骨下方，一片在左侧腋下。",
            "第三步：确保周围人员远离患者，按下分析按钮。",
            "第四步：如AED建议电击，确认无人接触患者后，按下电击按钮。",
            "第五步：电击后立即继续心肺复苏。"
        ]
        
        # 订阅
        self.image_sub = self.create_subscription(
            Image, camera_topic, self.image_callback, 10
        )
        
        # 发布
        self.guide_text_pub = self.create_publisher(String, '~/guide_text', 10)
        self.analysis_pub = self.create_publisher(String, '~/scene_analysis', 10)
        self.tts_pub = self.create_publisher(String, '~/tts_request', 10)
        
        # 服务
        self.create_service(Trigger, '~/start_cpr_guide', self.start_cpr_guide_callback)
        self.create_service(Trigger, '~/start_aed_guide', self.start_aed_guide_callback)
        self.create_service(Trigger, '~/next_step', self.next_step_callback)
        self.create_service(Trigger, '~/analyze_scene', self.analyze_scene_callback)
        self.create_service(Trigger, '~/stop_guide', self.stop_guide_callback)
        self.create_service(Empty, '~/init_finish', self.get_node_state)
        
        self.get_logger().info('\033[1;32m[MindPilot] 急救语音引导节点启动\033[0m')
        self.get_logger().info('服务列表:')
        self.get_logger().info('  - ~/start_cpr_guide : 开始心肺复苏引导')
        self.get_logger().info('  - ~/start_aed_guide : 开始AED使用引导')
        self.get_logger().info('  - ~/next_step       : 下一步')
        self.get_logger().info('  - ~/analyze_scene   : 分析当前场景')
        self.get_logger().info('  - ~/stop_guide      : 停止引导')
    
    def get_node_state(self, request, response):
        return response
    
    def image_callback(self, ros_image):
        """处理接收到的图像"""
        try:
            cv_image = self.bridge.imgmsg_to_cv2(ros_image, desired_encoding='bgr8')
            
            if self.image_queue.full():
                self.image_queue.get_nowait()
            self.image_queue.put(cv_image)
            self.latest_frame = cv_image
            
        except Exception as e:
            self.get_logger().error(f"图像处理错误: {str(e)}")
    
    def speak(self, text: str):
        """语音播报（使用阿里云 RealTimeTTS）"""
        self.get_logger().info(f'\033[1;33m[语音播报] {text}\033[0m')
        
        # 发布文本到话题
        msg = String()
        msg.data = text
        self.guide_text_pub.publish(msg)
        self.tts_pub.publish(msg)
        
        # 在线程中执行 TTS，避免阻塞
        def _speak_thread():
            try:
                if self.tts_instance is not None:
                    # 使用阿里云 RealTimeTTS
                    self.tts_instance.tts(text, model=tts_model, voice=voice_model)
                else:
                    self.get_logger().warn('TTS 未初始化，无法播报')
            except Exception as e:
                self.get_logger().error(f'TTS 错误: {str(e)}')
        
        threading.Thread(target=_speak_thread, daemon=True).start()
    
    def start_cpr_guide_callback(self, request, response):
        """开始心肺复苏引导"""
        self.is_guiding = True
        self.current_step = 0
        self.current_steps = self.cpr_steps
        
        self.speak("开始心肺复苏急救引导。请保持冷静，跟随我的指示操作。")
        
        # 延迟播报第一步
        def _delayed_first_step():
            time.sleep(4)  # 等待开场白播完
            if self.is_guiding and self.current_step < len(self.current_steps):
                self.speak(self.current_steps[self.current_step])
        
        threading.Thread(target=_delayed_first_step, daemon=True).start()
        
        response.success = True
        response.message = "CPR引导已启动"
        return response
    
    def start_aed_guide_callback(self, request, response):
        """开始AED使用引导"""
        self.is_guiding = True
        self.current_step = 0
        self.current_steps = self.aed_steps
        
        self.speak("开始AED除颤仪使用引导。")
        
        # 延迟播报第一步
        def _delayed_first_step():
            time.sleep(3)  # 等待开场白播完
            if self.is_guiding and self.current_step < len(self.current_steps):
                self.speak(self.current_steps[self.current_step])
        
        threading.Thread(target=_delayed_first_step, daemon=True).start()
        
        response.success = True
        response.message = "AED引导已启动"
        return response
    
    def next_step_callback(self, request, response):
        """进入下一步"""
        if self.is_guiding and hasattr(self, 'current_steps'):
            self.current_step += 1
            if self.current_step < len(self.current_steps):
                self.speak(self.current_steps[self.current_step])
                response.success = True
                response.message = f"步骤 {self.current_step + 1}/{len(self.current_steps)}"
            else:
                self.speak("引导完成。请持续观察患者状态，等待专业救援。")
                self.is_guiding = False
                response.success = True
                response.message = "引导已完成"
        else:
            response.success = False
            response.message = "当前没有进行中的引导"
        return response
    
    def analyze_scene_callback(self, request, response):
        """分析当前场景并给出建议"""
        if self.latest_frame is None:
            response.success = False
            response.message = "没有可用的摄像头画面"
            return response
        
        self.get_logger().info('\033[1;36m[场景分析] 正在分析当前画面...\033[0m')
        
        # 调用视觉大模型
        try:
            analysis = self.llm_client.vision_chat_cv2(
                prompt=SCENE_ANALYSIS_PROMPT,
                cv2_image=self.latest_frame,
                system_prompt=FIRST_AID_SYSTEM_PROMPT,
                model=DEFAULT_VL_MODEL,
                api_url=DEFAULT_VL_API_URL
            )
            
            # 发布分析结果
            msg = String()
            msg.data = analysis
            self.analysis_pub.publish(msg)
            
            # 语音播报
            self.speak(analysis)
            
            # 记录对话历史
            self.conversation_history.append({
                "role": "assistant",
                "content": analysis
            })
            
            self.get_logger().info(f'\033[1;36m[分析结果] {analysis}\033[0m')
            
            response.success = True
            response.message = analysis
            
        except Exception as e:
            error_msg = f"场景分析失败: {str(e)}"
            self.get_logger().error(error_msg)
            response.success = False
            response.message = error_msg
        
        return response
    
    def stop_guide_callback(self, request, response):
        """停止引导"""
        self.is_guiding = False
        self.speak("引导已停止。")
        response.success = True
        response.message = "引导已停止"
        return response
    
    def destroy_node(self):
        """清理节点"""
        self.running = False
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = FirstAidGuideNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('节点被用户中断')
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
