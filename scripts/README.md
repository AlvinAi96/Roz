# 维护与复核脚本

这些命令供项目维护者使用。它们读取模型文件、历史计划及运行目录，独立于任务运行层。

| 工作 | 入口 |
|---|---|
| [BEHAVIOR 两项抓取子任务](behavior/README.md) | `python scripts/behavior/run.py plan` |
| 复核 LIBERO-PRO Astra 封存与回放 | [只读核验](../artifacts/acceptance/libero-pro-40/check_latest.py) · [逐请求计价](astra_cost.py) |
| [RoboDojo 复核与重跑](robodojo/README.md) | `python3 scripts/robodojo/run.py check` |
| 在 RoboTwin 环境用 --run 复核已封存在线轨迹，或按编号回放历史发布包，可选导出 MP4 | [replay_robotwin.py](replay_robotwin.py) · [复现步骤](../docs/dual-arm.md#离线复现) |
| 不启动仿真，检查双臂合成目标的可达性 | [check_dual_ik.py](check_dual_ik.py) · [运行说明](../docs/dual-arm.md) |
| 检查下载权重大小和摘要 | `python scripts/verify_models.py 模型目录` |
| 核对 LIBERO 初态清单 | `python scripts/audit_initial_states.py --help` |
| 核对已有实验的发布包 | `python scripts/verify_public_checkpoint.py 导出目录` |
| 校验当前运行指纹和历史证据 | [离线核验](../artifacts/README.md#离线核验) |
| 渲染双相机视频并核对动作 | `python scripts/render_evaluation_video.py --help` |
| 导出冻结用例的观测帧回放 | `python scripts/export_observation_replay.py --help` |
| 导出已封存用例、程序和末次图像 | `python scripts/export_evaluation_checkpoint.py --plan 计划.json --output 新目录` |
| 审查旧版原生终局保持或中断 | `audit_release_hold.py` 和 `review_interrupted_case.py` |

先读脚本的参数说明，然后按[产物索引](../artifacts/README.md)定位输入。导出只写单独的新目录。人工审查中断用例之前，先核对实际工作进程已终止。

发布包的 `candidate-images/` 保留 Agent 实际收到的候选局部图，文件名是 SHA-256。离线校验会把这些图与模型回执和封存清单逐一对齐。
