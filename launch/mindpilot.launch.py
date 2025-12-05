#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 启动文件
启动寻路视角 + 急救语音引导节点
"""
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    # 声明参数
    camera_topic_arg = DeclareLaunchArgument(
        'camera_topic',
        default_value='/image_raw',
        description='摄像头话题名称 (通用: /image_raw, USB: /usb_cam/image_raw)'
    )
    
    show_pose_arg = DeclareLaunchArgument(
        'show_pose',
        default_value='true',
        description='是否显示人体骨架'
    )
    
    # 寻路视角节点 - 显示摄像头画面和人体检测
    pathfinding_view_node = Node(
        package='mindpilot',
        executable='pathfinding_view',
        name='pathfinding_view',
        output='screen',
        parameters=[{
            'camera_topic': LaunchConfiguration('camera_topic'),
            'show_pose': LaunchConfiguration('show_pose')
        }]
    )
    
    # 急救语音引导节点
    first_aid_guide_node = Node(
        package='mindpilot',
        executable='first_aid_guide',
        name='first_aid_guide',
        output='screen',
        parameters=[{
            'camera_topic': LaunchConfiguration('camera_topic'),
            'auto_guide': False
        }]
    )
    
    return LaunchDescription([
        camera_topic_arg,
        show_pose_arg,
        pathfinding_view_node,
        first_aid_guide_node
    ])
