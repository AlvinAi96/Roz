# 复核脚本

## 模块职责

从本地运行记录生成复核材料，检查视频、动作和判定能否对应。

先运行 `python scripts/review/脚本名.py --help` 查看输入。检查点可能含仿真状态，只能用于宿主侧复现。

| 脚本 | 用途 |
|---|---|
| [export_evaluation_checkpoint.py](export_evaluation_checkpoint.py) | 导出已封存用例的代码、判定和末次图像 |
| [export_observation_replay.py](export_observation_replay.py) | 导出观测回放，核对模型实际所见 |
| [review_interrupted_case.py](review_interrupted_case.py) | 审核未完成回合和重跑依据 |
| [verify_models.py](verify_models.py) | 核查模型文件与版本 |
| [verify_public_checkpoint.py](verify_public_checkpoint.py) | 核对 RGB-D 评测导出文件与可信清单 |

[运行入口](../README.md) · [回放说明](../../docs/guides/replay.md)
