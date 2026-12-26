# 操作 · 共用部件

## 模块职责

BEHAVIOR 将底盘和躯干登记在 [`action/common`](../../../../../configs/behavior/tools.json)。两者均不选臂，实际控制由 R1 Pro 适配器完成。每次只传一个操作键。

| 工具与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`base`](../../../benchmarks/behavior/bridge.py) | 导航到底盘目标位姿 | 里程系 `[x, y, yaw]`，米和弧度 | 估计位姿、执行步数和新画面 |
| [`torso`](../../../benchmarks/behavior/bridge.py) | 调整或复位躯干 | 4 个关节目标或 `"reset"` | 实测关节位置、执行步数和新画面 |

[底盘里程](../../../benchmarks/behavior/backend.py)由限速后的指令积分，受阻时可能漂移。移动后用新图复核。

[操作分类](../README.md) · [左右臂操作](../multi/README.md)
