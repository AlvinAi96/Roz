# 评测与统计测试

## 模块职责

检查任务拆分、调度、用量统计和结果封存。使用小批次或模拟输入。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行任务划分、批次调度、用量统计和结果封存测试。
python -m unittest discover -s tests/evaluation -v

# 单独验证计划冻结、断点续跑和成功率计算。
python -m unittest discover -s tests/evaluation -p 'test_evaluation.py' -v
```

`fixtures/` 中的对照程序只用于合成测试，由测试夹具授予专门权限。

| 文件 | 核对内容 |
|---|---|
| [test_astra_cost.py](test_astra_cost.py) | 重算分段价格，拒绝输入与缓存用量不一致的记录 |
| [test_evaluation.py](test_evaluation.py) | 检查计划冻结、篡改、重启、计分分母和用量缺失 |
| [test_interruption_review.py](test_interruption_review.py) | 用中断回执验证保守结算，禁止复跑已封存回合 |
| [test_parallel.py](test_parallel.py) | 验证并发进程隔离、设备分配、场景证据和续跑 |
| [test_quota.py](test_quota.py) | 模拟剩余额度，验证开跑前暂缓与恢复前复查 |
| [test_review_checkpoint.py](test_review_checkpoint.py) | 核对新旧评测材料、回传图像、短程序异常和原判，拒绝错序或缺失的证据 |
| [test_task_split.py](test_task_split.py) | 检查开发任务与正式任务的来源是否重叠 |
| [tabletop_reference.py](fixtures/tabletop_reference.py) | 合成对照策略，由评测用例调用，禁止用于在线决策 |
