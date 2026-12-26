# 规划 · 多臂

## 模块职责

RoboTwin 可以先比较几组左右臂目标，再用 [`move`](../../action/multi/README.md) 执行选中的一组。预检不会移动机器人。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`preview`](preview.py) | 试算一侧或两侧机械臂的路径 | `candidates`，含 1 至 4 组 `left`、`right` 目标，格式同 `move` | 每组的路径点数 `waypoints`，可用时附夹爪角度 `jaw`。无法规划时返回 `rejected` 原因 |

每个目标写成 `[x, y, z, yaw, grip]`，可在末尾追加倾角。位置用米，角度用度。省略的一侧保持原位。

预检通过表示能生成路径。是否有障碍、机器人能否跟上轨迹，仍需结合当前画面和执行反馈判断。

[规划分类](../README.md) · [双臂运动计算](../../../benchmarks/robotwin/control.py)
