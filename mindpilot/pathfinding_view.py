#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 寻路视角节点
功能：显示摄像头画面 + 人体检测框
"""
import cv2
import queue
import rclpy
import threading
import numpy as np
import mediapipe as mp
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_srvs.srv import Empty
from std_msgs.msg import String

from mindpilot.config import (
    CAMERA_TOPIC,
    DISPLAY_WIDTH, 
    DISPLAY_HEIGHT,
    DETECTION_CONFIDENCE,
    POSE_CONFIDENCE
)


class PathfindingViewNode(Node):
    """
    寻路视角节点
    - 订阅摄像头图像
    - 人体检测并绘制边界框
    - 显示实时画面
    """
    
    def __init__(self, name='pathfinding_view'):
        super().__init__(name)
        self.running = True
        
        # 声明参数
        self.declare_parameter('camera_topic', CAMERA_TOPIC)
        self.declare_parameter('show_pose', True)  # 是否显示骨架
        
        camera_topic = self.get_parameter('camera_topic').value
        self.show_pose = self.get_parameter('show_pose').value
        
        # 初始化 MediaPipe
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        # 人体姿态检测器
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=DETECTION_CONFIDENCE,
            min_tracking_confidence=POSE_CONFIDENCE,
            model_complexity=1
        )
        
        # 人脸检测器（用于额外的人体检测）
        self.mp_face = mp.solutions.face_detection
        self.face_detection = self.mp_face.FaceDetection(
            min_detection_confidence=DETECTION_CONFIDENCE
        )
        
        self.bridge = CvBridge()
        self.image_queue = queue.Queue(maxsize=2)
        self.latest_frame = None
        self.detection_count = 0
        
        # 订阅摄像头
        self.get_logger().info(f'\033[1;36m[摄像头] 订阅话题: {camera_topic}\033[0m')
        self.image_sub = self.create_subscription(
            Image, camera_topic, self.image_callback, 1  # QoS 改为 1
        )
        
        # 发布检测结果（用于其他节点）
        self.detection_pub = self.create_publisher(
            String, '~/detection_status', 10
        )
        
        # 提供当前帧给其他节点
        self.frame_pub = self.create_publisher(
            Image, '~/processed_frame', 1
        )
        
        # 服务：获取当前帧
        self.create_service(Empty, '~/init_finish', self.get_node_state)
        
        self.get_logger().info('\033[1;32m[MindPilot] 寻路视角节点启动\033[0m')
        
        # 启动显示线程
        threading.Thread(target=self.display_loop, daemon=True).start()
    
    def get_node_state(self, request, response):
        return response
    
    def image_callback(self, ros_image):
        """处理接收到的图像"""
        try:
            # 转换为 OpenCV 格式 (RGB)
            rgb_image = self.bridge.imgmsg_to_cv2(ros_image, desired_encoding='rgb8')
            # 转换为 BGR 用于 OpenCV 显示
            cv_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
            img_h, img_w = cv_image.shape[:2]
            
            # 转换为 RGB 供 MediaPipe 处理
            img_rgb = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            
            # 人体姿态检测
            pose_results = self.pose.process(img_rgb)
            
            # 人脸检测
            face_results = self.face_detection.process(img_rgb)
            
            detected = False
            
            # 绘制人体骨架
            if pose_results.pose_landmarks:
                detected = True
                if self.show_pose:
                    self.mp_drawing.draw_landmarks(
                        cv_image,
                        pose_results.pose_landmarks,
                        self.mp_pose.POSE_CONNECTIONS,
                        landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
                    )
                
                # 计算人体边界框
                landmarks = pose_results.pose_landmarks.landmark
                x_coords = [lm.x for lm in landmarks]
                y_coords = [lm.y for lm in landmarks]
                
                x_min = int(min(x_coords) * img_w) - 20
                x_max = int(max(x_coords) * img_w) + 20
                y_min = int(min(y_coords) * img_h) - 20
                y_max = int(max(y_coords) * img_h) + 20
                
                # 边界检查
                x_min = max(0, x_min)
                y_min = max(0, y_min)
                x_max = min(img_w, x_max)
                y_max = min(img_h, y_max)
                
                # 绘制人体边界框（绿色）
                cv2.rectangle(cv_image, (x_min, y_min), (x_max, y_max), (0, 255, 0), 2)
                cv2.putText(cv_image, 'PERSON', (x_min, y_min - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # 绘制人脸检测框
            if face_results.detections:
                detected = True
                for detection in face_results.detections:
                    bboxC = detection.location_data.relative_bounding_box
                    x = int(bboxC.xmin * img_w)
                    y = int(bboxC.ymin * img_h)
                    w = int(bboxC.width * img_w)
                    h = int(bboxC.height * img_h)
                    
                    # 绘制人脸框（蓝色）
                    cv2.rectangle(cv_image, (x, y), (x + w, y + h), (255, 0, 0), 2)
                    
                    # 显示置信度
                    confidence = int(detection.score[0] * 100)
                    cv2.putText(cv_image, f'Face {confidence}%', (x, y - 5),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
            
            # 添加状态信息
            status_text = "DETECTED" if detected else "SEARCHING"
            status_color = (0, 255, 0) if detected else (0, 165, 255)
            cv2.putText(cv_image, f'[MindPilot] Status: {status_text}', (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
            cv2.putText(cv_image, 'Press Q to quit', (10, img_h - 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
            
            # 发布检测状态
            if detected:
                self.detection_count += 1
                if self.detection_count % 30 == 0:  # 每30帧发布一次
                    msg = String()
                    msg.data = "person_detected"
                    self.detection_pub.publish(msg)
            
            # 发布处理后的帧
            processed_msg = self.bridge.cv2_to_imgmsg(cv_image, encoding='bgr8')
            self.frame_pub.publish(processed_msg)
            
            # 更新队列
            if self.image_queue.full():
                self.image_queue.get_nowait()
            self.image_queue.put(cv_image)
            self.latest_frame = cv_image
            
        except Exception as e:
            self.get_logger().error(f"图像处理错误: {str(e)}")
    
    def display_loop(self):
        """显示循环"""
        window_name = 'MindPilot - Pathfinding View'
        self.get_logger().info(f'[MindPilot] 等待摄像头图像... 话题: {self.get_parameter("camera_topic").value}')
        
        while self.running and rclpy.ok():
            try:
                image = self.image_queue.get(block=True, timeout=1.0)
                cv2.imshow(window_name, image)
                key = cv2.waitKey(1)
                if key in (ord('q'), ord('Q'), 27):  # Q 或 ESC 退出
                    self.running = False
                    break
                    
            except queue.Empty:
                # 没有图像时显示等待信息
                self.get_logger().info('[MindPilot] 等待摄像头图像...', throttle_duration_sec=5.0)
                continue
            except Exception as e:
                self.get_logger().error(f"显示错误: {str(e)}")
        
        cv2.destroyAllWindows()
        self.get_logger().info('[MindPilot] 显示窗口已关闭')
    
    def get_latest_frame(self):
        """获取最新帧（供其他模块调用）"""
        return self.latest_frame
    
    def destroy_node(self):
        """清理节点"""
        self.running = False
        self.pose.close()
        self.face_detection.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = PathfindingViewNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('节点被用户中断')
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
