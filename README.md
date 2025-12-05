# 🚑 MindPilot 救驾先锋

<p align="center">
  <b>基于华为 MindSpore 与具身智能的四足机器人 AED 极速投送系统</b>
</p>

<p align="center">
  <a href="#功能特性">功能特性</a> •
  <a href="#技术架构">技术架构</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="#使用指南">使用指南</a> •
  <a href="#华为技术栈">华为技术栈</a>
</p>

---

## 📖 项目简介

**MindPilot 救驾先锋** 是一个基于 ROS2 的四足机器人急救辅助系统。项目创新性地提出了 **"设备找人"** 的主动救援新范式，解决了传统急救中 AED "找不到"、"不会用" 的痛点问题。

心脏骤停救援存在"黄金4分钟"法则。在大型公共场所中，尽管配备了 AED（自动体外除颤器），但面临两大痛点：
- **找不到**：目击者在恐慌中难以快速定位固定 AED 的位置
- **不会用**：取到设备后缺乏专业指导，导致施救失败

当发生心脏骤停等紧急情况时，用户只需通过手机一键呼叫，搭载 AED 的机器狗"小援"便能：

- 🗺️ **自主导航**：利用 SLAM 建图与路径规划，极速抵达呼救者位置
- 👁️ **智能识别**：基于 MindSpore 视觉大模型识别倒地患者，精准定位
- 🗣️ **语音引导**：通过 TTS 实时播报 CPR/AED 使用步骤，指导非专业人员施救
- 📊 **状态监控**：图形化控制面板，实时显示摄像头、雷达、地图数据

## ✨ 功能特性

### 1. 综合控制面板 (`main_panel`) ⭐ 推荐使用

集成多视角信息展示与语音控制：

| 模块 | 功能 |
|------|------|
| 📷 摄像头画面 | 实时图像 + MediaPipe 人体骨架检测 |
| 🔵 激光雷达俯视图 | 360° 环境障碍物可视化 |
| 🗺️ SLAM 地图 | 实时建图与定位显示 |
| 🎤 语音控制面板 | 一键触发急救语音引导 |

**语音控制功能：**
- `[1]` 自我介绍 - 小援介绍自己
- `[2]` CPR 引导 - 心肺复苏步骤引导
- `[3]` AED 引导 - 除颤仪使用引导
- `[4]` 安全提示 - 环境安全提醒
- `[5]` 拨打120 - 急救电话提示
- `[6]` 鼓励语 - 给予救助人员鼓励

### 2. 自主导航与 SLAM (`navigation` / `slam`)

基于 ROS2 Nav2 导航栈实现：

- **SLAM 建图**：Cartographer / slam_toolbox 算法，构建环境栅格地图
- **路径规划**：A* 全局规划 + DWA 局部避障，实现动态避障与路径跟踪
- **目标追踪**：融合视觉识别与激光雷达数据，主动寻找倒地患者

### 3. 急救语音引导 (`first_aid_guide`)

- 🫀 心肺复苏 (CPR) 分步语音指导
- ⚡ AED 除颤仪使用语音引导
- 🤖 调用华为 ModelArts 视觉大模型 (Qwen2.5-VL-72B) 分析场景
- 📹 实时摄像头画面分析，判断救助动作是否正确

## 🏗️ 技术架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         用户端                                   │
│                    微信小程序 / Web                              │
└─────────────────────────────────┬───────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                         云端服务                                 │
│     ┌──────────────────┐    ┌──────────────────────────┐       │
│     │  华为云 ModelArts │    │       调度中心            │       │
│     │  - Qwen2.5-VL    │    │  - 多机调度              │       │
│     │  - DeepSeek-V3   │    │  - 状态监控              │       │
│     └──────────────────┘    └──────────────────────────┘       │
└─────────────────────────────────┬───────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                       机器人端 (边缘计算)                        │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                    ROS2 Humble                             │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐ │ │
│  │  │  MindPilot   │  │  Navigation  │  │  puppy_control   │ │ │
│  │  │  控制面板    │  │  自主导航    │  │  步态控制        │ │ │
│  │  └──────────────┘  └──────────────┘  └──────────────────┘ │ │
│  └────────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                     硬件层                                  │ │
│  │   树莓派5    激光雷达    摄像头    舵机    IMU    麦克风    │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## 🛠️ 华为技术栈

本项目深度集成华为全栈 AI 技术：

| 技术 | 用途 | 说明 |
|------|------|------|
| **华为云 ModelArts** | 视觉大模型 | Qwen2.5-VL-72B 场景分析、患者识别 |
| **华为云 ModelArts** | 文本大模型 | DeepSeek-V3.2 / Qwen3-235B 对话推理 |
| **昇思 MindSpore** | 模型训练 | 急救场景视觉识别模型微调 |
| **昇腾 Atlas 200i DK** | 边缘推理 | NPU 加速，毫秒级视觉推理（规划中） |
| **CANN** | 异构计算 | 端侧 AI 加速架构 |

### 端云协同架构

- **云端训练**：利用华为云 ModelArts 提供的充沛算力，使用 MindSpore 框架对 Qwen2.5-VL 进行急救场景（如倒地行人、担架、楼梯）的 LoRA 微调
- **端侧推理**：将训练好的模型部署于机器狗背负的 Atlas 200i DK A2 核心板，利用 CANN 异构计算架构实现毫秒级视觉推理

## 🚀 快速开始

### 环境要求

- Ubuntu 22.04 (树莓派 / x86_64)
- ROS2 Humble / Iron
- Python 3.10+
- OpenCV 4.x
- MediaPipe

### 安装

```bash
# 1. 克隆仓库
cd ~/ros2_ws/src
git clone https://github.com/your-repo/ros2.git

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env 文件，填入您的 API Key

# 3. 安装依赖
pip install mediapipe opencv-python dashscope requests

# 4. 编译
cd ~/ros2_ws
colcon build --packages-select mindpilot
source install/setup.bash
```

### 配置 API Key

> ⚠️ **重要**：API Key 通过环境变量配置，避免硬编码泄露

1. 复制配置模板：
```bash
cp .env.example .env
```

2. 编辑 `.env` 文件，填入您的 API Key：
```bash
# 阿里云 API (TTS 语音合成)
ALIYUN_API_KEY=your_aliyun_api_key

# 华为 ModelArts API (视觉大模型)
MODELARTS_API_KEY=your_modelarts_api_key
```

### 启动

```bash
# 1. 启动底层控制器
ros2 launch ros_robot_controller ros_robot_controller.launch.py

# 2. 启动运动控制
ros2 launch puppy_control puppy_control.launch.py

# 3. 启动综合控制面板（推荐）
ros2 launch mindpilot main_panel.launch.py
```

### 启动导航（可选）

```bash
# 启动 SLAM 建图
ros2 launch slam rviz_slam.launch.py

# 启动自主导航
ros2 launch navigation rviz_navigation.launch.py
```

## 📖 使用指南

### 控制面板快捷键

| 按键 | 功能 |
|------|------|
| `1-6` | 选择并播放语音内容 |
| `N` | 下一步（CPR/AED 引导模式） |
| `S` | 停止当前语音 |
| `Q` | 退出程序 |

### ROS2 话题

| 话题 | 类型 | 说明 |
|------|------|------|
| `/main_panel/tts_text` | `std_msgs/String` | TTS 播报文本 |
| `/scan` | `sensor_msgs/LaserScan` | 激光雷达数据 |
| `/map` | `nav_msgs/OccupancyGrid` | SLAM 地图 |
| `/image_raw` | `sensor_msgs/Image` | 摄像头图像 |
| `/cmd_vel` | `geometry_msgs/Twist` | 速度控制指令 |
| `/puppy/velocity` | `puppy_control_msgs/Velocity` | 四足速度控制 |

### 服务调用

```bash
# 开始 CPR 引导
ros2 service call /first_aid_guide/start_cpr_guide std_srvs/srv/Trigger

# 开始 AED 引导
ros2 service call /first_aid_guide/start_aed_guide std_srvs/srv/Trigger

# 分析当前场景（调用大模型）
ros2 service call /first_aid_guide/analyze_scene std_srvs/srv/Trigger

# 停止引导
ros2 service call /first_aid_guide/stop_guide std_srvs/srv/Trigger
```

## 📁 项目结构

```
mindpilot/
├── .env.example             # API Key 配置模板
├── package.xml              # ROS2 包描述
├── setup.py                 # Python 包配置
├── README.md                # 本文档
├── modelarts.md             # 华为 ModelArts API 文档
├── mindpilot/
│   ├── __init__.py
│   ├── config.py            # 配置文件（API Key 从环境变量读取）
│   ├── llm_client.py        # 华为 ModelArts 大模型客户端
│   ├── main_panel.py        # 综合控制面板节点
│   ├── pathfinding_view.py  # 寻路视角节点
│   └── first_aid_guide.py   # 急救语音引导节点
├── launch/
│   ├── mindpilot.launch.py       # 基础启动文件
│   ├── main_panel.launch.py      # 控制面板启动文件
│   └── mindpilot_full.launch.py  # 完整启动文件
└── resource/
    └── mindpilot
```

## 🎯 预期效果

| 指标 | 数值 |
|------|------|
| 响应速度 | 从呼救到机器狗启动延迟 < 2秒 |
| 识别准确率 | 对倒地行人的识别准确率 > 92% |
| 推理性能 | 视觉大模型端侧推理 15 FPS |
| 救援效率 | 相比传统方式响应时间缩短 50%+ |

## 📜 演示流程

1. **接收呼救**：用户通过小程序发起呼救
2. **自主导航**：机器狗规划路径，极速奔赴现场
3. **发现患者**：视觉大模型识别倒地患者
4. **CPR 引导**：分步语音播报心肺复苏操作
5. **场景分析**：调用大模型分析当前操作是否正确
6. **AED 引导**：如有 AED，切换到 AED 使用引导
7. **持续监护**：直到专业急救人员到达

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

本项目采用 MIT 许可证。

## 🙏 致谢

- [华为云 ModelArts](https://www.huaweicloud.com/product/modelarts.html)
- [昇思 MindSpore](https://www.mindspore.cn/)
- [ROS2](https://docs.ros.org/en/humble/)
- [MediaPipe](https://mediapipe.dev/)
- [PuppyPi 四足机器人](https://www.hiwonder.com/)

---

<p align="center">
  <b>🚑 救驾先锋 - 让急救触手可及</b>
  <br/>
  <i>Call for Life - Making First Aid Accessible</i>
</p>
