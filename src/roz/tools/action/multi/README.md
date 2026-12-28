# 操作 · 多臂

## 模块职责

三套基准都可以控制左右臂，但输入格式不同。先选对应的基准，再查工具。表中的距离用米，夹爪开度指令 `0` 为闭合，`1` 为张开。

## RoboTwin

目标写成 `[x, y, z, yaw, grip]`。前三项是两指尖中心的位置，`yaw` 是夹爪闭合方向角。第六项可指定相对竖直向下的倾角，省略时优先尝试竖直。

- 常规动作允许 0 至 75 度。
- 保持原闭爪指令时可选 0 至 89 度或 91 至 120 度。超过 90 度时指尖朝上。水平附近的方位不稳定，先用 [preview](../../planning/multi/README.md) 试算。
- `shift` 和 `carry` 沿用实测倾角。若读数落在 89 至 91 度之间，保持手腕滚转，选最近的可用倾角。直接指定 90 度仍会被拒绝。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`move`](../../../benchmarks/robotwin/control.py) | 移动一只手或同步移动双手 | `left`、`right` 中的一项或两项，省略侧保持原位 | 两手末端位置、夹爪指令和跟踪偏差。改道时附 `via_arm` 和 `via_xyz` |
| [`trial`](../../../benchmarks/robotwin/control.py) | 原地闭爪后分两小步试提 | `side` 为 `left`、`right` 或 `both` | 试提后的末端位置、跟踪偏差和新图 |
| [`shift`](../../../functions/geometry/object_pose.py) | 保持持物姿态移动单臂 | 已闭合的 `side` 和目标点 `point` | 实际末端位置和[暂停原因](../../../benchmarks/robotwin/checks/README.md) |
| [`carry`](transport.py) | 每只手独立持物收回，优先让夹爪留在画面内 | `side` 为 `left`、`right` 或 `both` | 收回后的末端位置和跟踪结果，或不可达原因 |
| [`place`](../../../benchmarks/robotwin/objects.py) | 按物体与支撑面的相对位置放置 | 持物侧 `side`、同帧中不同的物体 `item` 和目标 `goal` 编号 | 放置计划、执行中的位置修正或中断原因 |
| [`deposit`](transport.py) | 移到指定末端坐标后松爪 | 持物侧 `side` 和释放点 `point` | 到位与松爪反馈。偏离释放点时报告 `release_blocked` |
| [`open`](../../../benchmarks/robotwin/control.py) | 普通放置后原地松开一只手 | `side` 为 `left` 或 `right` | 新的夹爪指令和画面 |
| [`release`](../../../benchmarks/robotwin/control.py) | 双手交接时只松开交出手 | `giver` 为 `left` 或 `right`，双手都须已下发闭合指令 | 交出手松开后的状态，或交接条件不足的原因 |

[执行入口](../../../benchmarks/robotwin/episode.py)负责下发路径、检查跟踪误差并回传画面。要先试算路径，可用 [`preview`](../../planning/multi/README.md)。

`open` 和 `deposit` 松爪后，`settle_steps` 记录实际保持了几步。若这是最后一次可用操作且仍有控制步，最多保持两步再拍照。交接时用 `release`，不追加保持。见[松爪说明](../../../benchmarks/robotwin/README.md)。

## RoboDojo

位姿写成 `[x, y, z, qw, qx, qy, qz]`，使用世界坐标和单位四元数。可在同一次调用里指定双臂和夹爪。先移动手臂，再执行夹爪指令。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`left`](../../../benchmarks/robodojo/joint/motion.py) | 移动左臂 | 左手目标位姿 | 左手实测位姿、误差和执行步数 |
| [`right`](../../../benchmarks/robodojo/joint/motion.py) | 移动右臂 | 右手目标位姿 | 右手实测位姿、误差和执行步数 |
| [`left_grip`](../../../benchmarks/robodojo/joint/motion.py) | 调节左夹爪 | 0 到 1 的目标开度 | 左夹爪指令、实测指距和执行进度 |
| [`right_grip`](../../../benchmarks/robodojo/joint/motion.py) | 调节右夹爪 | 0 到 1 的目标开度 | 右夹爪指令、实测指距和执行进度 |
| [`hold`](../../../benchmarks/robodojo/joint/motion.py) | 保持当前目标，等待场景稳定 | 1 至 20 的整数步数，只能单独使用 | 执行步数、剩余预算和新观测 |

[每次返回](../../../benchmarks/robodojo/joint/planner.py)包含三路图像和机器人状态。单次最多执行 20 步。看到 `partial` 时先看实际位置，剩余路径不会自动继续。

## BEHAVIOR

每次只用一个操作键。七维位姿的排列与 RoboDojo 相同，坐标系改用机器人里程计 `odom`。传单个数字时只控制夹爪。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`left`](../../../benchmarks/behavior/bridge.py) | 移动左臂或开合左夹爪 | 左手目标位姿，或 `0`、`1` | 左手末端位姿、实测开度、是否接受和执行步数 |
| [`right`](../../../benchmarks/behavior/bridge.py) | 移动右臂或开合右夹爪 | 右手目标位姿，或 `0`、`1` | 右手末端位姿、实测开度、是否接受和执行步数 |

[底盘与躯干](../common/README.md) · [操作分类](../README.md) · [工具总览](../../README.md)
