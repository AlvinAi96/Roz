# X5 的相机和双臂控制

## 模块职责

连接 RoboDojo 仿真器与模型。每次拿到三路同步图像和机器人状态，再把模型给出的目标转换成关节动作。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`deploy.py`](deploy.py) | 接入仿真循环，在第一次观察和实际动作后取图，执行结束时关闭本次会话。 |
| [`base.py`](base.py) | 核对相机是否同步，只放行头部、左腕、右腕的图像以及允许公开的机器人状态。 |
| [`planner.py`](planner.py) | 在模型和仿真之间传递请求与反馈。等待超时后取消本次调用，防止迟到动作进入队列。 |
| [`geometry.py`](geometry.py) | 用相机标定和选定的对应像素估计三维位置，返回误差。 |
| [`motion.py`](motion.py) | 检查双臂目标位姿和夹爪开度，规划动作并报告实际走了几步。 |

[deploy.yml](deploy.yml) 是加载这套控制程序的配置。

## 为什么夹爪还没闭合

一次最多执行 20 个控制步。手臂先移动，夹爪指令随后执行。看到 `partial` 时检查实际位置，看到 `jaw_deferred` 时检查夹爪指令是否已发出。不要把目标开度当成实测开度。

重复观察只返回当前帧。新动作产生新观测后，三路画面一起更新。出现中断时，先对照 `host.json`、`receipt.json` 和[中断记录](../../../../../scripts/robodojo/incident.py)。

[基准入口](../README.md) · [相机与中断测试](../../../../../tests/benchmarks/test_robodojo_interruptions.py) · [授权范围](../../../../../docs/development/information-access.md)
