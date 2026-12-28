# 感知 · 共用

## 模块职责

把当前图像中的选点和区域换算成距离、位置和候选物体，供不同臂型使用。

像素 `[u, v]` 从原图左上角起算，向右、向下为正。距离用米。`obs_id` 标识观测，`candidate_id` 标识候选，`target_id` 标识本轮选定的目标。

## LIBERO-PRO

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`observe`](../../../runtime/session.py) | 读取当前状态 | `{}`，缺图可传 `resend` | 本体状态、画面和预算 |
| [`capture`](sensing.py) | 采集标定图像 | 主相机或腕相机，可选分辨率 | 图像、标定和采集编号 |
| [`measure`](measurement.py) | 按描述分割目标 | `obs_id`、目标短语 | 候选编号和框，深度有效时附基座系几何 |
| [`measure_color`](sensing.py) | 按颜色提取可见表面 | `capture_id`、红绿蓝之一 | 连通区域、表面估计和质量 |
| [`measure_region`](sensing.py) | 测量选定区域 | `capture_id`、像素框，可选种子点 | 可见表面、质量和测量事件编号 |
| [`triangulate`](sensing.py) | 从两幅图定位同一点 | 两个采集编号及各自对应像素 | 世界系坐标和重投影检查结果 |
| [`inspect_candidate`](candidate_image.py) | 放大候选核对外观 | `candidate_id` | 原图裁片、候选框和来源观测 |
| [`select_target`](target_identity.py) | 记录当前目标 | 候选、指令片段、选择依据，可选参照 | 目标编号和证据记录 |
| [`basket_opening`](basket.py) | 测量矩形容器开口 | 容器候选编号 | 口沿中心、方向、尺寸或证据不足原因 |
| [`propose_contact_alignment`](contact_alignment.py) | 估计夹爪接近方向 | 同帧部件和平面测量事件、阶段 | 候选位姿、外法向，入位时附开度建议 |

## RoboTwin

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`look`](../../../benchmarks/robotwin/episode.py) | 更新头部视角 | 可选 `queries` | 新图、末端位置、夹爪指令和可选候选 |
| [`measure`](depth.py) | 将深度像素还原为三维点 | 当前帧 `pixels`，取前 64 点 | 世界系 `xyz` 列表，无有效深度处为 `null` |
| [`measure_rim`](basket.py) | 重测圆形或椭圆形口沿 | 左上、右下两个像素 | 中心、外径、长轴角和可见范围 |
| [`inspect`](../../../benchmarks/robotwin/objects.py) | 在当前帧查找物体 | 1–4 个 `queries`，给标签或像素 | 分组候选、引用 `ref` 和抓取建议 |

例如 `{"op":"measure_rim","pixels":[[40,60],[165,186]]}`。选区尽量只框住一个口沿。中心在世界坐标系下，长度用米，长轴角用度。接近正圆时没有可靠的方向。口沿被挡时可能测不出来，外径也不能代表内部有多大空位。

## RoboDojo 与 BEHAVIOR

相机序号 0、1、2 依次为头部、左腕、右腕。

| 基准 | 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|---|
| RoboDojo | [`observe`](../../../benchmarks/robodojo/joint/planner.py) | 读取当前帧 | `{}` | 三路图、双臂状态、夹指读数和剩余步数 |
| RoboDojo | [`measure`](../../../benchmarks/robodojo/joint/geometry.py) | 双视角三角定位 | 1–12 组同名点，每组来自两台相机 | 各点的 `xyz`、射线间距 `gap_mm` 或错误 |
| BEHAVIOR | [`observe`](../../../benchmarks/behavior/bridge.py) | 查看机器人和环境 | `{}` | 三路图、底盘、躯干、末端与夹爪状态 |
| BEHAVIOR | [`pixels`](../../../benchmarks/behavior/bridge.py) | 定位可见点 | 1–32 个 `[相机, u, v]` | 里程系 `xyz` 列表，无效点为 `null` |
| BEHAVIOR | [`box`](../../../benchmarks/behavior/bridge.py) | 估计框内点云范围 | `[相机, u1, v1, u2, v2]` | 有效点数及各轴 10%、50%、90% 分位数 |

## 内部实现

下列模块供工具调用，模型不能直接按文件名调用。

| 源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [perception](perception.py) | 筛选区域并反投影 | RGB、深度、标定和选区 | 掩码、点云与质量指标 |
| [sam3](sam3.py) | 提交分割请求 | RGB、短语或框 | 分割候选与置信度 |
| [sam3_service](sam3_service.py) | 在独立进程执行 SAM 3 | 客户端请求、已加载的权重 | 编码后的掩码和分数 |
| [sensor_profile](sensor_profile.py) | 按配置模拟深度误差 | 深度帧、噪声参数与随机状态 | 处理后的深度帧 |

[感知分类](../README.md) · [同帧候选对比](../../../benchmarks/libero/queries.py) · [调用示例](../../../../../docs/guides/tool-guides.md)
