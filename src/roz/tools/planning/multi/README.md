# 规划 · 多臂

## 模块职责

比较一到四组左右臂目标。预检不会移动机器人，执行时另发[动作](../../action/multi/README.md)。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`preview`](preview.py) | RoboTwin 预检腕部和指尖路径 | `candidates` 内的双臂目标，格式同 `move` | 路点数、夹爪角度、可选的 `via_arm` 和 `via_xyz` 或拒绝原因 |
| [`preview`](../../../benchmarks/robodojo/joint/motion.py) | RoboDojo 比较可达性与预计控制步数 | `preview` 内的左右臂目标，可附开度 | `paths` 依次给出预计步数、预检长度或拒绝原因 |

RoboTwin 目标写成 `[x, y, z, yaw, grip]`，可在末尾追加[倾角](../../action/multi/README.md#robotwin)。位置用米，角度用度。[RoboDojo](../../../benchmarks/robodojo/joint/README.md) 目标使用米和四元数 `[x, y, z, qw, qx, qy, qz]`。省略的一侧保持原位。

RoboTwin 的[腕部和指尖检查](../../../benchmarks/robotwin/checks/README.md)用当前头部深度图筛查张爪路径。预检通过表示能生成路径。是否有其他障碍、机器人能否跟上轨迹，仍需结合画面和执行反馈判断。

[规划分类](../README.md) · [双臂运动计算](../../../benchmarks/robotwin/control.py)
