# 单臂批次评测

从 [评测命令](../../../docs/guides/evaluation.md) 开始。跨基准结果见[实验目录](../../../docs/benchmarks/README.md)。

| 顺序 | 代码 | 核对内容 |
|---|---|---|
| 1. 冻结 | [plan.py](plan.py) · [skill_snapshot.py](skill_snapshot.py) | 任务、初态、策略、权限、依赖、开发集重叠和技能证据 |
| 2. 调度 | [batch.py](batch.py) · [schedule.py](schedule.py) · [parallel.py](parallel.py) | 批次锁、设备、服务地址、队列和并发数 |
| 3. 准入 | [quota.py](quota.py) | 窗口和余额。无法确认时延后启动，不兑换额度 |
| 4. 执行 | [trial_worker.py](trial_worker.py) · [supervision.py](supervision.py) | 每个用例独立启动，保留超时和中断 |
| 5. 报告 | [evidence.py](evidence.py) · [metrics.py](metrics.py) · [report.py](report.py) | 重新核验文件、动作、终局、耗时和费用 |

## 续跑

只续跑原计划中未启动的用例。已有目录先核对封存。模型中断、原生失败和缺证据分列。变更运行代码、模型配置或判据后另建计划。

新增指标时先保留逐题证据，再定义分母、缺失值和汇总方式。同步 CLI、查看器和[评测测试](../../../tests/evaluation/test_evaluation.py)。
