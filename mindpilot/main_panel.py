#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 综合控制面板
功能：
1. 摄像头画面 + 人体检测
2. 激光雷达俯视图
3. SLAM 地图显示
4. 语音控制面板
"""
import cv2
import math
import queue
import rclpy
import threading
import numpy as np
import mediapipe as mp
from datetime import datetime
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, LaserScan
from nav_msgs.msg import OccupancyGrid, Odometry
from std_msgs.msg import String, Bool
from std_srvs.srv import Trigger, Empty

from mindpilot.config import (
    CAMERA_TOPIC,
    DISPLAY_WIDTH, 
    DISPLAY_HEIGHT,
    DETECTION_CONFIDENCE,
    POSE_CONFIDENCE,
    ALIYUN_API_KEY,
    ALIYUN_TTS_MODEL,
    ALIYUN_VOICE_MODEL
)

# TTS 相关
HAS_SPEECH = False
tts_model = ALIYUN_TTS_MODEL  # cosyvoice-v2
voice_model = ALIYUN_VOICE_MODEL  # longyumi_v2

try:
    import dashscope
    from speech import speech
    HAS_SPEECH = True
    dashscope.api_key = ALIYUN_API_KEY
    speech.set_volume(70)
except ImportError as e:
    print(f"[MindPilot] speech 模块导入失败: {e}")


# ==================== 语音内容定义 ====================

VOICE_CONTENTS = {
    "self_intro": {
        "name": "自我介绍",
        "text": "你好，我叫小援。我是一款基于树莓派和华为Mindspore的急救四足机器人。"
               "我可以帮助您进行急救指导，包括心肺复苏和AED除颤仪的使用。"
               "如果您遇到紧急情况，请不要慌张，跟随我的指示一步一步操作。"
    },
    "cpr_intro": {
        "name": "CPR 引导",
        "text": "开始心肺复苏急救引导。请保持冷静，跟随我的指示操作。"
    },
    "aed_intro": {
        "name": "AED 引导", 
        "text": "开始AED除颤仪使用引导。请找到AED设备。"
    },
    "environment_safe": {
        "name": "环境安全提示",
        "text": "请先确认周围环境安全，没有危险因素后再进行急救。"
    },
    "call_120": {
        "name": "拨打120",
        "text": "请立即拨打120急救电话，告知您的位置和患者情况。"
    },
    "encourage": {
        "name": "鼓励语",
        "text": "您做得很好！请继续保持，专业救援马上就到。"
    }
}

# CPR 步骤
CPR_STEPS = [
    "第一步：确认环境安全，观察周围有无危险。",
    "第二步：轻拍患者肩膀，大声呼唤，确认意识。",
    "第三步：如无反应，请立即拨打120急救电话。",
    "第四步：让患者仰卧，头部后仰，打开气道。",
    "第五步：观察胸部起伏，判断是否有呼吸，不超过10秒。",
    "第六步：如无呼吸，开始胸外按压。双手交叠，按压胸骨中下段。",
    "按压深度5到6厘米，频率每分钟100到120次。",
    "每按压30次，进行2次人工呼吸。",
    "持续进行心肺复苏，直到专业救援到达。您做得很棒！"
]

# AED 步骤
AED_STEPS = [
    "第一步：打开AED电源，按照语音提示操作。",
    "第二步：将电极片贴在患者裸露的胸部。一片在右锁骨下方，一片在左侧腋下。",
    "第三步：确保周围人员远离患者，不要接触。",
    "第四步：按下分析按钮，AED正在分析心律。",
    "第五步：如AED建议电击，确认无人接触患者后，按下电击按钮。",
    "第六步：电击后立即继续心肺复苏。每30次按压后2次人工呼吸。"
]


class MainPanelNode(Node):
    """
    MindPilot 综合控制面板
    整合显示：摄像头、激光雷达、SLAM地图、语音控制
    """
    
    def __init__(self, name='main_panel'):
        super().__init__(name)
        self.running = True
        
        # 声明参数
        self.declare_parameter('camera_topic', CAMERA_TOPIC)
        self.declare_parameter('scan_topic', '/scan')
        self.declare_parameter('map_topic', '/map')
        self.declare_parameter('odom_topic', '/odom')
        self.declare_parameter('window_width', 1280)
        self.declare_parameter('window_height', 720)
        
        camera_topic = self.get_parameter('camera_topic').value
        scan_topic = self.get_parameter('scan_topic').value
        map_topic = self.get_parameter('map_topic').value
        odom_topic = self.get_parameter('odom_topic').value
        self.window_width = self.get_parameter('window_width').value
        self.window_height = self.get_parameter('window_height').value
        
        # 初始化
        self.bridge = CvBridge()
        self.lock = threading.Lock()
        
        # 数据接收标志
        self.camera_received = False
        self.scan_received = False
        self.map_received = False
        self.odom_received = False
        
        # 初始化 MediaPipe
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=DETECTION_CONFIDENCE,
            min_tracking_confidence=POSE_CONFIDENCE,
            model_complexity=1
        )
        self.mp_face = mp.solutions.face_detection
        self.face_detection = self.mp_face.FaceDetection(
            min_detection_confidence=DETECTION_CONFIDENCE
        )
        
        # 图像数据
        self.current_camera_image = None
        self.map_image = None
        self.human_detected = False
        
        # 激光雷达数据
        self.scan_ranges = []
        self.scan_angle_min = 0.0
        self.scan_angle_increment = 0.0
        
        # 机器人位姿
        self.robot_x = 0.0
        self.robot_y = 0.0
        self.robot_yaw = 0.0
        
        # SLAM 地图
        self.map_resolution = 0.05
        self.map_origin = (0, 0)
        
        # TTS 相关
        self.tts_instance = None
        self.tts_busy = False
        self.current_guide_mode = None  # 'cpr' or 'aed'
        self.current_step = 0
        
        if HAS_SPEECH:
            try:
                self.tts_instance = speech.RealTimeTTS(log=self.get_logger())
                self.get_logger().info('\033[1;32m[语音] 阿里云 TTS 已初始化\033[0m')
            except Exception as e:
                self.get_logger().error(f'TTS 初始化失败: {e}')
        
        # 语音控制界面状态
        self.voice_buttons = []
        self.selected_button = -1
        self._init_voice_buttons()
        
        # 订阅话题
        self.get_logger().info(f'[订阅] 摄像头: {camera_topic}')
        self.camera_sub = self.create_subscription(
            Image, camera_topic, self.camera_callback, 10
        )
        
        self.get_logger().info(f'[订阅] 激光雷达: {scan_topic}')
        self.scan_sub = self.create_subscription(
            LaserScan, scan_topic, self.scan_callback, 10
        )
        
        self.get_logger().info(f'[订阅] SLAM地图: {map_topic}')
        self.map_sub = self.create_subscription(
            OccupancyGrid, map_topic, self.map_callback, 10
        )
        
        self.odom_sub = self.create_subscription(
            Odometry, odom_topic, self.odom_callback, 10
        )
        
        # 发布
        self.tts_pub = self.create_publisher(String, '~/tts_text', 10)
        
        # 服务
        self.create_service(Empty, '~/init_finish', self.get_node_state)
        
        self.get_logger().info('\033[1;32m[MindPilot] 综合控制面板启动\033[0m')
        self.get_logger().info('=' * 50)
        self.get_logger().info('快捷键:')
        self.get_logger().info('  1-6: 选择语音内容')
        self.get_logger().info('  N: 下一步(CPR/AED引导)')
        self.get_logger().info('  S: 停止当前语音')
        self.get_logger().info('  Q: 退出')
        self.get_logger().info('=' * 50)
        
        # 启动显示线程
        threading.Thread(target=self.display_loop, daemon=True).start()
    
    def _init_voice_buttons(self):
        """初始化语音按钮"""
        self.voice_buttons = [
            {"key": "1", "id": "self_intro", "name": "自我介绍"},
            {"key": "2", "id": "cpr_intro", "name": "CPR 引导"},
            {"key": "3", "id": "aed_intro", "name": "AED 引导"},
            {"key": "4", "id": "environment_safe", "name": "安全提示"},
            {"key": "5", "id": "call_120", "name": "拨打120"},
            {"key": "6", "id": "encourage", "name": "鼓励语"},
        ]
    
    def get_node_state(self, request, response):
        return response
    
    # ==================== 回调函数 ====================
    
    def camera_callback(self, msg: Image):
        """摄像头图像回调"""
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            cv_image = cv2.resize(cv_image, (640, 480))
            
            # 人体检测
            img_rgb = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pose_results = self.pose.process(img_rgb)
            face_results = self.face_detection.process(img_rgb)
            
            detected = False
            
            # 绘制人体骨架
            if pose_results.pose_landmarks:
                detected = True
                self.mp_drawing.draw_landmarks(
                    cv_image,
                    pose_results.pose_landmarks,
                    self.mp_pose.POSE_CONNECTIONS,
                    landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
                )
                
                # 计算边界框
                landmarks = pose_results.pose_landmarks.landmark
                img_h, img_w = cv_image.shape[:2]
                x_coords = [lm.x for lm in landmarks]
                y_coords = [lm.y for lm in landmarks]
                
                x_min = int(max(0, min(x_coords) * img_w - 20))
                x_max = int(min(img_w, max(x_coords) * img_w + 20))
                y_min = int(max(0, min(y_coords) * img_h - 20))
                y_max = int(min(img_h, max(y_coords) * img_h + 20))
                
                cv2.rectangle(cv_image, (x_min, y_min), (x_max, y_max), (0, 255, 0), 2)
                cv2.putText(cv_image, 'PERSON', (x_min, y_min - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # 绘制人脸
            if face_results.detections:
                detected = True
                img_h, img_w = cv_image.shape[:2]
                for det in face_results.detections:
                    bbox = det.location_data.relative_bounding_box
                    x = int(bbox.xmin * img_w)
                    y = int(bbox.ymin * img_h)
                    w = int(bbox.width * img_w)
                    h = int(bbox.height * img_h)
                    cv2.rectangle(cv_image, (x, y), (x + w, y + h), (255, 0, 0), 2)
                    conf = int(det.score[0] * 100)
                    cv2.putText(cv_image, f'Face {conf}%', (x, y - 5),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
            
            with self.lock:
                self.current_camera_image = cv_image
                self.human_detected = detected
                if not self.camera_received:
                    self.camera_received = True
                    self.get_logger().info('\033[1;32m✓ 摄像头数据已接收\033[0m')
                    
        except Exception as e:
            self.get_logger().error(f'摄像头处理错误: {e}')
    
    def scan_callback(self, msg: LaserScan):
        """激光雷达回调"""
        with self.lock:
            self.scan_ranges = list(msg.ranges)
            self.scan_angle_min = msg.angle_min
            self.scan_angle_increment = msg.angle_increment
            if not self.scan_received:
                self.scan_received = True
                self.get_logger().info('\033[1;32m✓ 激光雷达已接收\033[0m')
    
    def map_callback(self, msg: OccupancyGrid):
        """SLAM地图回调"""
        try:
            width = msg.info.width
            height = msg.info.height
            data = np.array(msg.data).reshape((height, width))
            
            image = np.zeros((height, width, 3), dtype=np.uint8)
            image[data == -1] = [128, 128, 128]  # 未知区域
            image[data == 0] = [255, 255, 255]   # 自由空间
            image[data > 50] = [0, 0, 0]         # 障碍物
            image = cv2.flip(image, 0)
            
            with self.lock:
                self.map_image = image
                self.map_resolution = msg.info.resolution
                self.map_origin = (msg.info.origin.position.x, msg.info.origin.position.y)
                if not self.map_received:
                    self.map_received = True
                    self.get_logger().info('\033[1;32m✓ SLAM地图已接收\033[0m')
        except Exception as e:
            self.get_logger().error(f'地图处理错误: {e}')
    
    def odom_callback(self, msg: Odometry):
        """里程计回调"""
        with self.lock:
            self.robot_x = msg.pose.pose.position.x
            self.robot_y = msg.pose.pose.position.y
            o = msg.pose.pose.orientation
            self.robot_yaw = math.atan2(2*(o.w*o.z + o.x*o.y), 1-2*(o.y*o.y + o.z*o.z))
            if not self.odom_received:
                self.odom_received = True
                self.get_logger().info('\033[1;32m✓ 里程计已接收\033[0m')
    
    # ==================== 语音功能 ====================
    
    def speak(self, text: str):
        """语音播报"""
        if not text:
            return
            
        self.get_logger().info(f'\033[1;33m[TTS] {text[:50]}...\033[0m')
        
        # 发布到话题
        msg = String()
        msg.data = text
        self.tts_pub.publish(msg)
        
        def _speak_thread():
            try:
                with self.lock:
                    self.tts_busy = True
                
                if self.tts_instance is not None:
                    self.tts_instance.tts(text, model=tts_model, voice=voice_model)
                else:
                    self.get_logger().warn('TTS 未初始化')
            except Exception as e:
                self.get_logger().error(f'TTS 错误: {e}')
            finally:
                with self.lock:
                    self.tts_busy = False
        
        threading.Thread(target=_speak_thread, daemon=True).start()
    
    def play_voice_content(self, content_id: str):
        """播放预设语音内容"""
        if content_id in VOICE_CONTENTS:
            content = VOICE_CONTENTS[content_id]
            self.get_logger().info(f'播放: {content["name"]}')
            
            # 如果是 CPR/AED 引导，启动步骤模式
            if content_id == "cpr_intro":
                self.current_guide_mode = "cpr"
                self.current_step = 0
                self.speak(content["text"])
            elif content_id == "aed_intro":
                self.current_guide_mode = "aed"
                self.current_step = 0
                self.speak(content["text"])
            else:
                self.current_guide_mode = None
                self.speak(content["text"])
    
    def next_guide_step(self):
        """下一步引导"""
        if self.current_guide_mode == "cpr":
            if self.current_step < len(CPR_STEPS):
                self.speak(CPR_STEPS[self.current_step])
                self.current_step += 1
            else:
                self.speak("心肺复苏引导已完成。请继续保持，等待专业救援到达。")
                self.current_guide_mode = None
        elif self.current_guide_mode == "aed":
            if self.current_step < len(AED_STEPS):
                self.speak(AED_STEPS[self.current_step])
                self.current_step += 1
            else:
                self.speak("AED使用引导已完成。请继续进行心肺复苏。")
                self.current_guide_mode = None
        else:
            self.get_logger().warn('当前没有进行中的引导')
    
    def stop_speech(self):
        """停止语音"""
        self.current_guide_mode = None
        self.current_step = 0
        self.get_logger().info('语音引导已停止')
    
    # ==================== 绘制函数 ====================
    
    def _create_lidar_view(self, size=280) -> np.ndarray:
        """创建激光雷达俯视图"""
        img = np.zeros((size, size, 3), dtype=np.uint8)
        center = size // 2
        max_range = 5.0
        
        # 绘制背景网格
        for r in [1, 2, 3, 4, 5]:
            radius = int(r / max_range * (size // 2 - 10))
            cv2.circle(img, (center, center), radius, (40, 40, 40), 1)
            # 标注距离
            cv2.putText(img, f'{r}m', (center + radius - 15, center - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.3, (80, 80, 80), 1)
        
        # 绘制十字线
        cv2.line(img, (center, 10), (center, size - 10), (40, 40, 40), 1)
        cv2.line(img, (10, center), (size - 10, center), (40, 40, 40), 1)
        
        # 绘制激光点
        with self.lock:
            if self.scan_ranges:
                for i, r in enumerate(self.scan_ranges):
                    if 0.1 < r < max_range:
                        angle = self.scan_angle_min + i * self.scan_angle_increment
                        x = int(center + r / max_range * (size//2-10) * math.sin(-angle))
                        y = int(center - r / max_range * (size//2-10) * math.cos(-angle))
                        if 0 <= x < size and 0 <= y < size:
                            # 根据距离改变颜色
                            if r < 1.0:
                                color = (0, 0, 255)  # 红色 - 近距离
                            elif r < 2.5:
                                color = (0, 255, 255)  # 黄色 - 中距离
                            else:
                                color = (0, 255, 0)  # 绿色 - 远距离
                            cv2.circle(img, (x, y), 2, color, -1)
        
        # 机器人位置（中心红点+方向箭头）
        cv2.circle(img, (center, center), 6, (0, 0, 255), -1)
        cv2.arrowedLine(img, (center, center), (center, center-25), (255, 255, 255), 2)
        
        # 标题
        cv2.putText(img, 'LiDAR View', (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        return img
    
    def _create_voice_panel(self, width=280, height=380) -> np.ndarray:
        """创建语音控制面板"""
        panel = np.zeros((height, width, 3), dtype=np.uint8)
        
        # 标题
        cv2.putText(panel, 'Voice Control', (10, 25),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 165, 0), 2)
        cv2.line(panel, (10, 35), (width - 10, 35), (100, 100, 100), 1)
        
        # 绘制按钮
        btn_y = 50
        btn_height = 35
        for i, btn in enumerate(self.voice_buttons):
            y1 = btn_y + i * (btn_height + 8)
            y2 = y1 + btn_height
            
            # 按钮背景
            if self.selected_button == i:
                cv2.rectangle(panel, (10, y1), (width - 10, y2), (0, 120, 0), -1)
            else:
                cv2.rectangle(panel, (10, y1), (width - 10, y2), (60, 60, 60), -1)
            
            cv2.rectangle(panel, (10, y1), (width - 10, y2), (100, 100, 100), 1)
            
            # 按钮文字
            text = f"[{btn['key']}] {btn['name']}"
            cv2.putText(panel, text, (20, y1 + 24),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
        
        # 当前状态
        status_y = btn_y + len(self.voice_buttons) * (btn_height + 8) + 20
        cv2.line(panel, (10, status_y - 10), (width - 10, status_y - 10), (100, 100, 100), 1)
        
        # TTS 状态
        tts_status = "Speaking..." if self.tts_busy else "Ready"
        tts_color = (0, 255, 255) if self.tts_busy else (0, 255, 0)
        cv2.putText(panel, f'TTS: {tts_status}', (10, status_y + 10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, tts_color, 1)
        
        # 引导模式状态
        if self.current_guide_mode:
            mode_name = "CPR" if self.current_guide_mode == "cpr" else "AED"
            steps = CPR_STEPS if self.current_guide_mode == "cpr" else AED_STEPS
            cv2.putText(panel, f'Mode: {mode_name} ({self.current_step}/{len(steps)})', 
                       (10, status_y + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 200, 0), 1)
            cv2.putText(panel, '[N] Next Step', (10, status_y + 55),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
        else:
            cv2.putText(panel, 'Mode: Idle', (10, status_y + 35),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        
        # 操作提示
        cv2.putText(panel, '[S] Stop  [Q] Quit', (10, height - 15),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (100, 100, 100), 1)
        
        return panel
    
    def _create_combined_display(self) -> np.ndarray:
        """创建综合显示画面"""
        combined = np.zeros((self.window_height, self.window_width, 3), dtype=np.uint8)
        
        with self.lock:
            # 摄像头画面
            if self.current_camera_image is not None:
                cam = self.current_camera_image.copy()
            else:
                cam = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(cam, "Waiting for camera...", (180, 240),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)
            
            # SLAM 地图
            if self.map_image is not None:
                map_disp = cv2.resize(self.map_image.copy(), (280, 280))
            else:
                map_disp = np.zeros((280, 280, 3), dtype=np.uint8)
                cv2.putText(map_disp, "No SLAM Map", (70, 140),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 1)
            
            cam_ok = self.camera_received
            scan_ok = self.scan_received
            map_ok = self.map_received
            detected = self.human_detected
        
        # 创建激光雷达视图
        lidar = self._create_lidar_view(280)
        
        # 创建语音控制面板
        voice_panel = self._create_voice_panel(280, 380)
        
        # === 布局 ===
        # 左侧: 摄像头画面 (640x480)
        combined[20:500, 20:660] = cam
        
        # 右上: SLAM 地图 (280x280)
        combined[20:300, 680:960] = map_disp
        
        # 右中: 激光雷达 (280x280)
        combined[320:600, 680:960] = lidar
        
        # 最右: 语音控制面板 (280x380)
        panel_x = 980
        panel_y = 20
        panel_h, panel_w = voice_panel.shape[:2]
        if panel_x + panel_w <= self.window_width and panel_y + panel_h <= self.window_height:
            combined[panel_y:panel_y+panel_h, panel_x:panel_x+panel_w] = voice_panel
        
        # === 边框 ===
        cv2.rectangle(combined, (20, 20), (660, 500), (100, 100, 100), 1)
        cv2.rectangle(combined, (680, 20), (960, 300), (100, 100, 100), 1)
        cv2.rectangle(combined, (680, 320), (960, 600), (100, 100, 100), 1)
        cv2.rectangle(combined, (980, 20), (1260, 400), (100, 100, 100), 1)
        
        # === 标签 ===
        cv2.putText(combined, 'Camera + Detection', (20, 515),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(combined, 'SLAM Map', (680, 315),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # === 顶部标题 ===
        title = "MindPilot - XiaoYuan Emergency Rescue Robot"
        cv2.putText(combined, title, (20, 715),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 165, 0), 2)
        
        # === 状态栏 ===
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(combined, time_str, (self.window_width - 200, 715),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)
        
        # 传感器状态
        status = f"[CAM:{'OK' if cam_ok else '--'}] [SCAN:{'OK' if scan_ok else '--'}] [MAP:{'OK' if map_ok else '--'}]"
        status_color = (0, 255, 0) if (cam_ok and scan_ok) else (0, 165, 255)
        cv2.putText(combined, status, (400, 715),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 1)
        
        # 人体检测状态
        if detected:
            cv2.putText(combined, "[PERSON DETECTED]", (20, 540),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        # 机器人位置
        pos_str = f"Robot: X={self.robot_x:.2f} Y={self.robot_y:.2f} Yaw={math.degrees(self.robot_yaw):.1f}"
        cv2.putText(combined, pos_str, (680, 620),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
        
        return combined
    
    def handle_key(self, key: int):
        """处理按键"""
        if key == ord('1'):
            self.selected_button = 0
            self.play_voice_content("self_intro")
        elif key == ord('2'):
            self.selected_button = 1
            self.play_voice_content("cpr_intro")
        elif key == ord('3'):
            self.selected_button = 2
            self.play_voice_content("aed_intro")
        elif key == ord('4'):
            self.selected_button = 3
            self.play_voice_content("environment_safe")
        elif key == ord('5'):
            self.selected_button = 4
            self.play_voice_content("call_120")
        elif key == ord('6'):
            self.selected_button = 5
            self.play_voice_content("encourage")
        elif key in (ord('n'), ord('N')):
            self.next_guide_step()
        elif key in (ord('s'), ord('S')):
            self.stop_speech()
        elif key in (ord('q'), ord('Q'), 27):  # Q 或 ESC
            self.running = False
    
    def display_loop(self):
        """显示循环"""
        window_name = 'MindPilot - XiaoYuan Control Panel'
        self.get_logger().info('[MindPilot] 启动显示窗口...')
        
        # 播放欢迎语
        threading.Timer(2.0, lambda: self.speak("你好，我是小援，急救四足机器人。随时准备为您提供急救指导。")).start()
        
        while self.running and rclpy.ok():
            try:
                combined = self._create_combined_display()
                cv2.imshow(window_name, combined)
                key = cv2.waitKey(30) & 0xFF
                
                if key != 255:  # 有按键
                    self.handle_key(key)
                    
            except Exception as e:
                self.get_logger().error(f"显示错误: {e}")
        
        cv2.destroyAllWindows()
        self.get_logger().info('[MindPilot] 显示窗口已关闭')
    
    def destroy_node(self):
        """清理节点"""
        self.running = False
        self.pose.close()
        self.face_detection.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MainPanelNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('节点被用户中断')
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
