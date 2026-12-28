# 批量运行单臂任务

## 模块职责

`roz evaluate` 把一组任务和初始状态保存成计划，逐题运行，再统计成功率、时间和费用。当前这条命令用于 LIBERO-PRO、Robosuite 和轻量桌面示例。想看四套基准分别怎么跑，请看[评测说明](../../../docs/benchmarks/README.md)。

## 运行前固定哪些内容

| 脚本名称 | 负责做什么 |
|---|---|
| [`plan.py`](plan.py) | 把任务、初态、权限、策略版本写进 `plan.json`，检查与开发用例是否重叠。 |
| [`schedule.py`](schedule.py) | 决定每道题使用哪块显卡、哪些模型服务，以及可以同时跑几道题。 |
| [`skill_snapshot.py`](skill_snapshot.py) | 对照实验启用已验证技能时，核对版本并将当次内容保存到批次目录。 |
| [`quota.py`](quota.py) | 在线评测前检查剩余额度，无法确认时推迟启动。 |

## 怎样逐题执行

| 脚本名称 | 负责做什么 |
|---|---|
| [`batch.py`](batch.py) | 读取计划、锁定批次，按顺序选择还没启动的用例。 |
| [`parallel.py`](parallel.py) | 给并发用例分配独立进程，收到停止请求后不再发新任务。 |
| [`supervision.py`](supervision.py) | 监督单个用例的启动、超时和退出，保存实际步数和结束记录。 |
| [`trial_worker.py`](trial_worker.py) | 创建该题的仿真环境和会话，执行策略，保存结果。 |

## 成绩从哪里来

| 脚本名称 | 负责做什么 |
|---|---|
| [`evidence.py`](evidence.py) | 逐题核对文件和计划。缺少记录时标明未运行或证据不全。 |
| [`metrics.py`](metrics.py) | 计算用时和吞吐。多题并行时，重叠时间只计一次。 |
| [`report.py`](report.py) | 分别统计已启动、已结束、原生成功、用量和费用。 |

## 第一次看结果

按[批量执行任务](../../../examples/README.md#2-批量执行任务)中的步骤运行桌面示例。两个用例都只移动一步，未完成抓取。`completed` 表示程序执行结束，判断任务是否成功要看原生结果是否为 `PASS`。

续跑只处理原计划里从未启动的用例。已经失败或中断的记录都保留。代码、配置或判据改变后用新计划。

[运行命令](../../../docs/guides/evaluation.md) · [评测测试](../../../tests/evaluation/README.md) · [源码导航](../README.md)
