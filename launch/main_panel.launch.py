#!/usr/bin/env python3
# encoding: utf-8
"""
MindPilot 综合控制面板启动文件
启动小援急救机器人的综合显示界面
包含：摄像头、激光雷达、SLAM地图、语音控制
"""
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.conditions import IfCondition
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    """生成启动描述"""
    
    # 声明参数
    camera_topic_arg = DeclareLaunchArgument(
        'camera_topic',
        default_value='/image_raw',
        description='摄像头话题名称'
    )
    
    scan_topic_arg = DeclareLaunchArgument(
        'scan_topic',
        default_value='/scan',
        description='激光雷达话题名称'
    )
    
    map_topic_arg = DeclareLaunchArgument(
        'map_topic',
        default_value='/map',
        description='SLAM地图话题名称'
    )
    
    start_camera_arg = DeclareLaunchArgument(
        'start_camera',
        default_value='false',
        description='是否启动摄像头节点'
    )
    
    # 主控制面板节点
    main_panel_node = Node(
        package='mindpilot',
        executable='main_panel',
        name='main_panel',
        output='screen',
        parameters=[{
            'camera_topic': LaunchConfiguration('camera_topic'),
            'scan_topic': LaunchConfiguration('scan_topic'),
            'map_topic': LaunchConfiguration('map_topic'),
            'window_width': 1280,
            'window_height': 720,
        }],
    )
    
    return LaunchDescription([
        camera_topic_arg,
        scan_topic_arg,
        map_topic_arg,
        start_camera_arg,
        main_panel_node,
    ])
