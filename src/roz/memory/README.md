# 任务记忆和历史经验

## 模块职责

机器人刚看见杯子在盘子旁边，下一步如何记住这件事？使用 [Runtime](../runtime/session.py) 的会话通过这里保存计划、判断和观测依据。机器人移动或恢复到旧状态后，先前的位置可能已经失效。

**四套标准评测都关闭历史经验检索。** 只有明确开启任务先验的对照实验，才允许使用其他回合的经验。

## 本次任务用什么

| 脚本名称 | 负责做什么 |
|---|---|
| [`task.py`](task.py) | 记录计划、当前步骤和模型从观测中得到的判断。切换执行分支时清理失效的位置记录。 |

## 对照实验怎样使用历史经验

| 脚本名称 | 负责做什么 |
|---|---|
| [`retrieval.py`](retrieval.py) | 按本次授权查询或保存经验，评测时仅从预先选定的快照读取。 |
| [`library.py`](library.py) | 保存经验原文和来源，核对任务记录与文件是否一致，按条件查找条目。 |
| [`validation.py`](validation.py) | 比较加入候选经验前后的两份评测，核对成功率、提升幅度和动作数。 |
| [`admission.py`](admission.py) | 读取候选配置，组织验证。达到事先写明的要求才允许登记。 |
| [`skills.py`](skills.py) | 按名称和版本保存通过验证的内容、适用条件和验证报告。 |

## 容易混淆的三个地方

- 改模型每次都能看到的操作说明，去 [skills](../skills/README.md)。
- 查模型这一次看了什么、做了什么，去 [records](../records/README.md)。
- 比较一条历史经验能否改善表现，先按[评测说明](../../../docs/guides/evaluation.md)固定两组相同的留出用例。

两组实验只改变待验证的经验。预先指定最低成功率 `min_rate`、最低提升 `min_gain` 和动作上限 `max_actions`。文字经验还要指定 `experience_id`。用 `roz skill admit --config 候选.yaml` 验证，改动后重新登记版本。

[验证测试](../../../tests/agent/test_skill_admission.py) · [权限测试](../../../tests/agent/test_unprivileged_memory.py) · [源码导航](../README.md)
