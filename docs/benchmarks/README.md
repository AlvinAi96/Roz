# 评测范围

## 模块职责

下表是固定清单。每页独立报告原生判定、逐题录像、人工复核和复现方法。

| 基准 | 本地任务 | 计分单位 |
|---|---|---|
| [LIBERO-PRO](libero.md) | 4 组各 10 题 | 每题 1 个初态 |
| [RoboTwin](robotwin.md) | Clean 双臂 50 题 | 每题 1 个稳定初态 |
| [RoboDojo](robodojo.md) | 4 类 34 题 | 每题 1 个布局 |
| [BEHAVIOR](behavior.md) | 2 项抓取子目标 | 每项 25 个实例 |

运行 `python -m scripts.benchmarks --json` 导出清单。此命令不启动仿真。
