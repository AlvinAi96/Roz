# 会话记忆和经验入库

[task.py](task.py) 保存当前会话的计划和事实。[retrieval.py](retrieval.py) 处理历史经验查询，[library.py](library.py) 校验来源、索引和排序。默认策略关闭任务先验，不读取历史解法。

## 新增可复用经验

1. 从开发回合提炼受限程序或带观测证据的文字经验，写清适用条件。
2. 用相同留出用例冻结基线和候选。候选只增加待验证内容。预先写明最低原生成功率 `min_rate`、绝对增益 `min_gain` 和动作上限 `max_actions`。
3. 执行 `roz skill admit --config 候选.yaml`。[入库流程](admission.py) 核对两份计划、逐例证据和版本。文字候选还要指定 `experience_id`。
4. 在仓库外的实验目录保存版本、条件、验证记录和摘要。与[模型操作指引](../skills/README.md)分开维护。改动正文或程序时使用新版本，重新验证。

[冻结规则](../../../docs/guides/evaluation.md) · [入库测试](../../../tests/agent/test_skill_admission.py) · [权限测试](../../../tests/agent/test_unprivileged_memory.py)
