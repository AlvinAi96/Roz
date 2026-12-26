# 配置

| 文件 | 用途 | 调用在线模型 |
|---|---|---|
| [tabletop.yaml](tabletop.yaml) | 本地一步示例 | 否 |
| [libero_can_manual.yaml](libero_can_manual.yaml) | 单臂手动调试，需分割与逆解服务 | 否 |
| [libero_can.yaml](libero_can.yaml) | 由模型决策的单次会话 | 是 |
| [libero_pro_eval.yaml](libero_pro_eval.yaml) | 固定程序测试，运行前填写服务地址 | 否 |
| [libero.json](libero.json) | LIBERO-PRO 任务、初态、模型、配额和预算 | 加 `--run` 后调用 |
| [robotwin.json](robotwin.json) | RoboTwin 任务顺序和起始种子 | 读取清单不调用 |

`backend` 决定机器人和控制器，`seed` 选择初态。`limits` 限制动作数、保留步数、程序数和秒数。每次评测使用新输出目录。

RoboDojo 的指令在 [instructions.json](../scripts/robodojo/instructions.json)，BEHAVIOR 的任务和种子在 [protocol.py](../scripts/behavior/protocol.py)。`python -m scripts.benchmarks --json` 汇总四套定义。

新增工具改[基准权限](../src/roz/benchmarks/README.md)。安装原生依赖参见[版本清单](requirements-native.lock.txt)和[安装步骤](../docs/installation.md)。
