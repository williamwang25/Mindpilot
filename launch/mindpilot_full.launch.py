#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 完整系统启动文件
包含：
- USB 摄像头
- 寻路视角（人体检测）
- 急救语音引导
"""
import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    # 获取 peripherals 包路径
    try:
        peripherals_dir = get_package_share_directory('peripherals')
    except Exception:
        peripherals_dir = '/home/ubuntu/ros2_ws/src/peripherals'
    
    # 参数声明
    camera_topic_arg = DeclareLaunchArgument(
        'camera_topic',
        default_value='/usb_cam/image_raw',
        description='摄像头话题名称'
    )
    
    # USB 摄像头 launch
    usb_cam_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(peripherals_dir, 'launch', 'usb_cam.launch.py')
        )
    )
    
    # MindPilot 寻路视角节点
    pathfinding_view_node = Node(
        package='mindpilot',
        executable='pathfinding_view',
        name='pathfinding_view',
        output='screen',
        parameters=[{
            'camera_topic': LaunchConfiguration('camera_topic'),
            'show_pose': True
        }]
    )
    
    # MindPilot 急救语音引导节点
    first_aid_guide_node = Node(
        package='mindpilot',
        executable='first_aid_guide',
        name='first_aid_guide',
        output='screen',
        parameters=[{
            'camera_topic': LaunchConfiguration('camera_topic')
        }]
    )
    
    return LaunchDescription([
        camera_topic_arg,
        usb_cam_launch,
        pathfinding_view_node,
        first_aid_guide_node
    ])
