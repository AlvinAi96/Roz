# 操作 · 单臂

## 模块职责

LIBERO 可以直接跟踪一条已规划的路径，也可以从当前画面完成一段抓放。先用[感知工具](../../perception/common/README.md)选中物体，再把对应编号交给下面的工具。

## 抓取与放置

`target_id` 表示已经选定的目标，`candidate_id` 表示一次观测中测得的候选。`max_steps` 限制本次最多执行多少步。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`grasp_visible`](closed_grasp.py) | 接近、闭爪、试提并核对目标 | `target_id`、`candidate_id`，默认上限 600 步 | 抓取状态、停止阶段、试提与目标核对记录 |
| [`place_visible`](closed_place.py) | 将已夹持的物体放到指定位置 | 目标、持物候选、目的地编号和放置关系。放在两物之间还需第二参照物。默认 500 步 | 放置阶段、松爪后的位置核对或停止原因 |
| [`transfer_visible`](closed_transfer.py) | 在一次调用中完成抓取和放置 | 目标、候选和目的地编号，关系为 `on` 或 `inside`。默认 1000 步 | 抓取和放置的分段结果，未完成时给出中断阶段 |
| [`adjust_view`](view_adjustment.py) | 小幅调整手臂后重新拍摄 | `target_pose`、`camera`，持物时传 `held_candidate_id`。默认 70 步 | 移动状态、新观测编号或失败原因 |
| [`translate_visible`](contact_translation.py) | 保持夹持，沿指定方向分段平移 | 接触测量事件、世界系位移向量（米），总长 0.01 至 0.25 米。默认 300 步 | 各段移动与随动核对结果、停止位置 |

两种放置操作都可用 `withdraw_after_release` 控制松爪后是否撤回，默认撤回。

视觉放置到表面（`on`）时，夹爪可能先碰到高于支撑面的圆沿。工具从目的地当前点云拟合圆沿，按需抬高松爪位置。圆心下方也测到支撑面时才向圆心对齐。放入容器和相邻放置沿用各自的规划。

## 轨迹与夹爪

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`step`](../../../runtime/session.py) | 向当前控制器发送动作 | 原生动作向量 `action`，可选重复次数 `repeat`（1 至 1000） | 最后一次观测、实际步数、剩余预算和事件编号 |
| [`gripper`](gripper.py) | 张开、闭合或调到指定开度 | `open`、`close` 或 `preset`。预设时传 `opening_m`（米），默认 16 步 | 实测开度、开度变化和实际步数。是否抓住需另行核对 |
| [`execute_joint_path`](tracking.py) | 跟踪[规划工具](../../planning/single/README.md)生成的路径 | `plan_id`、夹爪指令 `gripper`，默认 300 步 | 到位状态、跟踪误差、实际步数或停止原因 |
| [`go_home`](../../planning/single/control.py) | 规划并返回起始关节位置 | 可选 `max_steps` | 回位结果或无法规划、跟踪的原因 |

## 可选策略

**默认关闭。** 只有当前会话配置了对应服务，[适配器](../../../benchmarks/libero/adapter.py)才会把工具提供给模型。上面的抓取和放置工具无需配置这两项策略。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`execute_learned_policy`](learned.py) | 让本机 HTTP 服务预测动作，由 Roz 检查并执行 | `policy_id`、`instruction`，可选目标、夹爪指令、步数和容差 | 状态、实际步数、推理时间和停止检查 |
| [`run_vla`](vla.py) | 用当前图像和指令预测并执行短动作 | `instruction`，默认 15 步 | 执行状态、实际步数、最近观测和事件编号 |

如果你有自己训练的动作策略，可以把它部署为本机 HTTP 服务，用 `execute_learned_policy` 接入。

1. 按[本机服务示例](../../../../../tests/tools/test_remote_policy.py)准备配置，运行 `roz policy inspect --file SERVICE.json` 校验。
2. 手动会话在 `roz host` 命令中加入 `--learned-policy SERVICE.json`。批量评测在[冻结计划](../../../eval/plan.py)前，把配置文件路径写入评测规格的 `learned_policies` 列表。

## 内部实现

| 模块 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [trial_lift.py](trial_lift.py) | 原地试提受阻时检查短撤方案 | 持物测量、当前姿态和净空 | 短撤与后续试提的执行结果 |
| [visual_descent.py](visual_descent.py) | 复核空爪下探时的指尖障碍 | 可见表面、指尖位置和路径检查 | 允许继续的范围或停止原因 |
| [remote_policy.py](remote_policy.py) | 校验本机 HTTP 服务的请求与响应 | 策略配置和观测 | 注册信息或预测动作 |
| [vla_protocol.py](vla_protocol.py) | 编解码策略服务消息 | 彩色图、编码器状态和指令 | 经校验的请求与回复数据 |
| [vla_service.py](vla_service.py) | 运行本机视觉语言动作模型 | 模型权重和预测请求 | 预测动作序列与来源信息 |
| [vla_action.py](vla_action.py) | 把模型动作转成机器人指令 | 末端位姿增量和当前关节状态 | 单步关节指令或转换失败原因 |

[操作分类](../README.md) · [调用参数](../../../runtime/segments/worker.py) · [结果检查](../../verification/common/README.md)
