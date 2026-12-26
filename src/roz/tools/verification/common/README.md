# 检查 · 共用

## 模块职责

检查只解释本轮证据。`UNKNOWN` 表示证据不足，`NOT_CHECKED` 表示尚未检查。原生任务结果由宿主另行判定。

## LIBERO-PRO

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`check`](checks.py) | 核对一项条件 | 带 `kind` 的条件及其参数 | 判定、原因和可用证据 |
| [`verify_target`](../../perception/common/target_identity.py) | 确认当前候选仍是已选目标 | 目标、参照、当前候选编号和阶段 | 身份连续性判断与证据编号 |
| [`check_grasp`](grasp_check.py) | 判断物体是否随夹爪移动 | 前后候选，可选试提候选和目标编号 | 抓持判断、原因和观测证据 |
| [`check_place`](place_check.py) | 核对松爪后是否稳定且位置正确 | 两次独立观测的物体候选、目的地、`on` 或 `inside` | 稳定性、空间关系和判定依据 |
| [`check_collision`](../../planning/single/control.py) | 检查关节姿态或已有路径 | 关节向量或 `plan_id` | 冲突检查结果、范围和原因 |

## RoboTwin

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`compare`](../../../functions/geometry/object_pose.py) | 比较物体和支撑面 | 同帧的 `item`、`goal` 两个不同引用 | 水平偏移、投影重叠、垂直间隙和角度差 |
| [`alignment`](alignment.py) | 检查工具是否对准目标 | 依次选工具后端、作用端、目标三个像素 | 作用轴、轴向间距、横向修正量和偏差毫米数 |

## 内部实现

| 源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [destination_identity](destination_identity.py) | 复核静止目的地 | 两帧候选及可见深度 | 共享区域与矛盾比例，证据不足时为空 |
| [visual_progress](visual_progress.py) | 判断相对位移是否达标 | 部件和参照物前后四次测量、位移阈值 | 相对位移向量、距离与判定 |

[检查分类](../README.md) · [观测条件](../../../benchmarks/libero/adapter.py)
