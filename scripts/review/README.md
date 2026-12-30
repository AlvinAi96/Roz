# 复核脚本

## 模块职责

从本地运行记录生成复核材料，检查视频、动作和判定能否对应。

命令行脚本可用 `--help` 查看输入。检查点可能含仿真状态，只能用于宿主侧复现。含程序、图片和回执的导出目录默认保持私有，分享前须[单独复核](../../src/roz/records/README.md#共享记录前)。

| 脚本 | 用途 |
|---|---|
| [export_evaluation_checkpoint.py](export_evaluation_checkpoint.py) | 导出已封存用例的代码、判定和末次图像 |
| [export_observation_replay.py](export_observation_replay.py) | 导出观测回放，核对模型实际所见 |
| [policy_evidence.py](policy_evidence.py) | 供导出和校验共用，配对请求、操作、回执与回传图片 |
| [program_stats.py](program_stats.py) | 只读统计四套基准的短程序请求与异常 |
| [review_interrupted_case.py](review_interrupted_case.py) | 处置中断后遗留的工作进程，写入复核结果并封存该次尝试，取消计分资格 |
| [verify_models.py](verify_models.py) | 核查模型文件与版本 |
| [verify_public_checkpoint.py](verify_public_checkpoint.py) | 核对 RGB-D 评测导出文件与可信清单 |

## 导出与校验 LIBERO-PRO 评测材料

从仓库根目录运行。`OUT` 指向已有评测目录，`EXPORT` 必须是批次目录以外的新路径。

```bash
python scripts/review/export_evaluation_checkpoint.py --plan "$OUT/batch/plan.json" --output "$EXPORT"
python scripts/review/verify_public_checkpoint.py "$EXPORT"
```

导出前核对原计划和封存摘要。校验时需有可信的 `manifest.json`。离线校验只依赖 Python 标准库，请将 `policy_evidence.py` 和 `program_stats.py` 与校验脚本放在一起。校验覆盖默认 RGB-D 权限、会话隔离、终局判定、动作和程序计数。只导出部分用例时，整批成功率保持未知。

新版材料带有 `schema=2`，保留已封存的策略日志。每路相机只取实际回传的最后一张全图，`final.png` 优先取主相机。候选局部图单独存放。校验也支持旧版分段程序包，沿用旧包的选图规则。

## 复核短程序

将 `RUN` 指向单个回合目录。LIBERO-PRO 读取 `private/codex-policy-result.json`，RoboTwin 读取 `agent.json`，RoboDojo 读取 `receipt.json`，BEHAVIOR 读取 `policy.json`。

```bash
python scripts/review/program_stats.py --run "$RUN"
```

每次 `execute` 请求只归入一类。程序正常返回记为 `completed`，程序自身异常记为 `failed_programs`，接口或受限解释器拒绝程序记为 `rejected`。明确的操作失败记为 `action_failed`，部分执行、路径被拒或预算截止等提前停止记为 `stopped`，缺少回执或结果不明记为 `unknown`。

LIBERO-PRO 宿主在程序首次提交操作时计入 `programs`。首次操作前的异常也属于一次请求，因此 `requests` 可能大于 `programs`。校验输出的 `program_stats` 按模型回执汇总，逐例的 `recorded_failed_programs` 保留宿主原值。`roz report`、原始封存和成功率均保持原口径。
