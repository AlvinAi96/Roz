# 规划 · 单臂

## 模块职责

LIBERO 用这些工具选抓取点、算关节轨迹和找落点。拿到 `plan_id` 后，调用 [`execute_joint_path`](../../action/single/README.md) 才会移动。

## 抓取

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`prepare_grasp`](prepare.py) | 从图中找目标并试算接近路径 | 观测编号 `obs_id`、目标描述 `target`，可选像素点 `pixel_xy` | 目标候选编号及可用的接近计划，有歧义时列出候选 |
| [`grasp_candidates`](cylinder.py) | 用可见点云估计夹爪应从哪里接近 | `candidate_id`，几何类型可选 `auto`、`cylinder`、`surface` | 基座系下的接近位姿、抓取位姿和拟合结果 |
| [`propose_grasps`](motion.py) | 为支持俯视夹取的夹爪生成抓取建议 | 拍摄编号 `capture_id` 和颜色，或已有测量事件 `measurement_event` | 候选抓取方案。缺少夹爪参数或表面证据时返回 `UNKNOWN` |

## 运动

位姿 `target_pose` 包含坐标系 `frame`（`base` 或 `world`）、位置 `position`（米）和姿态 `quaternion_wxyz`（四元数）。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`solve_ik`](motion.py) | 从末端位置反求各关节角度 | `position`，可选 `quaternion_wxyz` | 关节解、误差或无解原因 |
| [`plan_motion`](control.py) | 求到达指定位姿的运动路径 | `target_pose`，可补充持物编号、试抓位姿、直线要求或接触测量事件 | 规划状态、可用时的 `plan_id` 和检查结果 |
| [`plan_candidates`](control.py) | 从多组目标中选择可行路径 | `candidates`，含 1 至 6 组目标位姿及可选抓取参数 | 选中项下标、计划和逐项尝试记录 |
| [`plan_joint_path`](control.py) | 已知目标关节角时直接规划 | 目标关节数组 `joints` | 计划编号、路径信息或规划失败原因 |

读 `collision_status` 确认是否检查过障碍。`NOT_CHECKED` 表示尚未检查。

## 放置

下面两个工具在[单臂配置](../../../../../configs/libero/tools.json)开放，计算代码放在 [common](../common/README.md)。返回的是物体落点，换算成夹爪位姿后才能用于运动规划。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`placement_candidates`](../common/placement_geometry.py) | 在支撑面上或容器口内找放置点 | 目的地 `reference_id`、物体 `candidate_id`、关系 `on` 或 `inside` | 最多 5 个基座系支撑点或入口点，以及各点剩余间隙 |
| [`propose_relative_placement`](../common/relative_placement.py) | 在参照物旁或两物之间找落点 | 同帧参照物和物体编号、相对关系。`between` 另需 `second_reference_id` | 最多 3 个带方向的基座系落点，或缺少支撑面的原因 |

## 内部实现

以下模块由上面的工具或抓放流程调用。

| 模块 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [surface_grasp.py](surface_grasp.py) | 根据物体截面选择夹取方向 | 可见点云、夹爪尺寸 | 截面拟合及可夹方向 |
| [approach.py](approach.py) | 计算从上方接近的路径 | 目标测量、抓取位姿 | 直线下探路径或阻塞原因 |
| [approach_recovery.py](approach_recovery.py) | 空爪接近停滞后换角度 | 原目标和当前观测 | 一次替代接近尝试的结果 |
| [lift_preview.py](lift_preview.py) | 闭爪前预估试提空间 | 当前目标、夹爪位姿和障碍 | 试提与短撤的可选方向 |
| [carry_route.py](carry_route.py) | 检查带物搬运路线 | 持物几何、障碍、目的地 | 分段路径或受阻位置 |
| [payload_clearance.py](payload_clearance.py) | 计算持物贴近障碍时的退让方向 | 当前持物模型和近邻表面 | 短移建议或不可退让的原因 |
| [pyroki_service.py](pyroki_service.py) | 在独立进程接收逆解请求 | 机器人参数和目标位姿 | 求解结果或错误信息 |
| [pyroki_solver.py](pyroki_solver.py) | 用 PyRoki 计算关节解 | 运动链、关节初值、末端目标 | 候选关节角和误差 |

[规划分类](../README.md) · [单臂操作](../../action/single/README.md) · [调用参数](../../../runtime/segments/worker.py)
