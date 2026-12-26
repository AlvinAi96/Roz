# 操作

## 模块职责

执行模型选定的动作，记录实际步数、最新状态和中断位置。

- [`single`](single/README.md) 控制一条机械臂及其夹爪，支持轨迹跟踪和连续抓放。
- [`multi`](multi/README.md) 选择左右臂，执行单侧动作、同步移动或交接。
- [`common`](common/README.md) 控制不依赖臂数的部件，当前为 BEHAVIOR 的底盘和躯干。

动作可能只完成了一部分。先读实测反馈和剩余预算，再决定下一步。

[工具总览](../README.md) · [调用方式](../../../../docs/development/policy-standard.md)
