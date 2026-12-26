# 评测脚本

在仓库根目录运行 `python -m scripts.benchmarks` 查看各套题数。追加 `libero`、`robotwin`、`robodojo` 或 `behavior` 可查看任务顺序与初态。`--json` 导出完整清单。

| 基准 | 启动和复核 |
|---|---|
| [LIBERO-PRO](libero/README.md) | 冻结单题，启动分割与逆解服务，核对原生终局 |
| [RoboTwin](robotwin/README.md) | 在独立双臂环境运行，离线重放关节指令 |
| [RoboDojo](robodojo/README.md) | 校验资产和布局，运行单题，合成三路录像 |
| [BEHAVIOR](behavior/README.md) | 自检后按实例顺序运行，再逐步核验 |

## 共用脚本

| 文件 | 用途 |
|---|---|
| [astra_cost.py](astra_cost.py) | 按请求回执估算美元等效成本 |
| [verify_models.py](verify_models.py) | 校验本地 SAM 3 和 π₀.₅ 权重 |
| [review_interrupted_case.py](review_interrupted_case.py) | 复核已中断的冻结评测 |
| [export_evaluation_checkpoint.py](export_evaluation_checkpoint.py) · [verify_public_checkpoint.py](verify_public_checkpoint.py) | 导出和核验封存的观测、代码和判定 |
| [export_observation_replay.py](export_observation_replay.py) | 将已保存的观测帧转为视频 |

运行产物放在仓库之外。评测结果统一写入[实验目录](../docs/benchmarks/README.md)。
