#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 配置文件
救驾先锋四足机器人控制系统 - API 配置

API Key 说明：
    - 从环境变量读取，避免硬编码泄露
    - 在项目根目录创建 .env 文件配置（参考 .env.example）
    - 或在系统环境变量中设置
"""
import os

# ==================== 加载 .env 文件 ====================
def _load_env_file():
    """从 .env 文件加载环境变量"""
    env_paths = [
        os.path.join(os.path.dirname(__file__), '..', '..', '.env'),  # mindpilot/.env
        os.path.join(os.path.dirname(__file__), '..', '..', '..', '.env'),  # ros2/.env
        '/home/ubuntu/ros2_ws/.env',  # 机器人端默认路径
    ]
    
    for env_path in env_paths:
        if os.path.exists(env_path):
            try:
                with open(env_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            key, value = line.split('=', 1)
                            key = key.strip()
                            value = value.strip().strip('"').strip("'")
                            if key and value and key not in os.environ:
                                os.environ[key] = value
                break
            except Exception:
                pass

_load_env_file()

# ==================== 阿里云 API 配置（TTS 语音合成）====================

ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY", "")
ALIYUN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
ALIYUN_TTS_MODEL = "cosyvoice-v2"  # 阿里云 TTS 模型
ALIYUN_VOICE_MODEL = "longyumi_v2"  # 音色

# ==================== 华为 ModelArts API 配置（大模型）====================

# API Key (从环境变量读取)
MODELARTS_API_KEY = os.environ.get("MODELARTS_API_KEY", "")

# DeepSeek-V3.2 文本模型配置
DEEPSEEK_API_URL = "https://api.modelarts-maas.com/v2/chat/completions"
DEEPSEEK_MODEL = "deepseek-v3.2-exp"

# Qwen3-235B-A22B 文本模型配置
QWEN_TEXT_API_URL = "https://api.modelarts-maas.com/v1/chat/completions"
QWEN_TEXT_MODEL = "qwen3-235b-a22b"

# Qwen2.5-VL-72B-32K 图像理解模型配置
QWEN_VL_API_URL = "https://api.modelarts-maas.com/v1/chat/completions"
QWEN_VL_MODEL = "qwen2.5-vl-72b"

# 默认使用的模型
DEFAULT_TEXT_MODEL = DEEPSEEK_MODEL
DEFAULT_TEXT_API_URL = DEEPSEEK_API_URL
DEFAULT_VL_MODEL = QWEN_VL_MODEL
DEFAULT_VL_API_URL = QWEN_VL_API_URL

# ==================== 急救语音引导提示词 ====================

FIRST_AID_SYSTEM_PROMPT = """你是 MindPilot 救驾先锋急救助手，一个专业的急救指导AI。
你的任务是通过语音引导救助人对患者进行急救操作，包括AED使用和心肺复苏(CPR)。

请遵循以下原则：
1. 指令清晰简洁，每次只给出一个步骤
2. 使用平和但有紧迫感的语气
3. 根据摄像头画面观察患者状态和救助人动作
4. 及时给予鼓励和纠正

急救流程：
1. 确认环境安全
2. 判断患者意识和呼吸
3. 呼叫120急救电话
4. 进行心肺复苏(CPR)
5. 使用AED除颤仪

回复要求：
- 每次回复不超过50字
- 使用中文
- 适合语音播报
"""

SCENE_ANALYSIS_PROMPT = """请分析当前摄像头画面，描述你观察到的情况：
1. 是否有人倒地或需要急救？
2. 救助人员的位置和动作是什么？
3. 当前急救操作是否正确？需要什么指导？

请用简短的一句话回答，适合语音播报。"""

# ==================== 音频资源路径 ====================

# 获取程序所在路径
CODE_PATH = os.path.abspath(os.path.dirname(__file__))
AUDIO_PATH = os.path.join(CODE_PATH, 'resources', 'audio')

# 确保资源目录存在
os.makedirs(AUDIO_PATH, exist_ok=True)

# ==================== 摄像头配置 ====================

# 默认摄像头话题
# - 通用: /image_raw
# - USB 摄像头: /usb_cam/image_raw
# - 深度摄像头: /depth_cam/rgb/image_raw
CAMERA_TOPIC = '/image_raw'
DISPLAY_WIDTH = 640
DISPLAY_HEIGHT = 480

# ==================== 人体检测配置 ====================

# MediaPipe 人体检测置信度阈值
DETECTION_CONFIDENCE = 0.5
POSE_CONFIDENCE = 0.5
