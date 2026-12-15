# 当前任务与经验库

区分本轮计划、观测解释、失败反思和可跨任务检索的经验。

## 设计思路

计划变化后只继承未变前缀的状态。动作发生或恢复分支时清空位置等事实。长期记录携带原始事件与校验摘要，默认关闭跨任务检索。

## 阅读顺序

先看 [会话](../runtime/session.py) 的 set_plan 和 remember，再看 TaskMemory.fork 对每一类字段的处理。

- [task.py](task.py) 保存当前计划与事实。
- [retrieval.py](retrieval.py) 将会话和经验查询关联起来。
- [library.py](library.py) 收集、校验、索引和排序经验。

## 接口与调用

在会话内执行 `event = session.observe()["evidence_event"]`，再执行 `session.remember("检查视角", "需补拍", event)`。这条解释可以在 `session.context()["facts"]` 中找到。经验库的 `ExperienceStore.add(root, draft)` 读取原始运行目录并验证引用。它不提供独立验证集的成绩。

恢复后，`context.recent_failures` 保存失败反思及待离开分支最近四条失败或未知的抓取、放置检查。同分支恢复只查存档之后的检查。`checks` 内的判定、事件编号和观测引用用于复盘，当前分支的动作仍需重新观测。可在调试页按分支和事件编号打开原始证据。

## 依赖方向

任务内状态由运行层更新。经验库读取记录与程序证据，无权驱动环境。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期新分支丢弃旧事实，伪造证据无法入库。

```bash
python -m unittest discover -s tests -p 'test_experience.py' -v
```

## 技能候选怎样入库

1. 用开发运行提炼一段受限程序，或用现有经验入口保存一条 Markdown 做法及观测证据。
2. 在两份批次配置里声明相同的留出用例、运行设置、开发记录和 `skill_admission`。三个门槛分别为 `min_rate`（候选原生成功率）、`min_gain`（相对基线的绝对增益）、`max_actions`（单例动作上限）。使用冻结后的配置执行两批。文字经验使用同一 Agent，候选批次只多出指定经验。
3. 用 `roz skill admit --config 候选.yaml` 读回两批证据。候选配置包含 name、version、summary、conditions，以及 baseline、candidate 两个 plan.json 的路径和 library 目录。文字候选再填 experience_id。
4. 通过后生成 `library/技能名/版本/`。SKILL.md 写用法，validation.json 写逐例对照，manifest.json 保存报告与正文摘要。程序候选另有 program.py，文字候选另有原始经验条目。规则失败时命令保留判定结果，不新增技能版本。

[validation.py](validation.py) 核对两组清单、原生判定与动作账单。[admission.py](admission.py) 读取候选配置。[skills.py](skills.py) 的 SkillLibrary 登记和复核每个版本。

启用检索时，在开发任务 YAML 中配置 `task_prior: true` 和 `skill_library` 的绝对路径。Agent 使用 `search_experience` 获取满足当前适用条件的 verified_skills，再按当前观测决定是否采用。人工可用 `roz skill search --library 路径 --query 抬升 --context 条件.json` 查找。正式默认会话禁用经验库。

已经登记的版本与实际检索证据见[技能目录](../../../skills/README.md)。

需要量化技能复用时，使用[冻结技能配置](../../../docs/evaluation.md#冻结指定技能版本)。入库计划提供技能验证来源；新清单须使用与已声明开发来源及入库用例隔离的测试初态。评测会话读取指定版本的副本。

`python -m unittest tests.test_skill_admission -v` 用轻量环境覆盖脚本入库与文本入库。文本用同一个本地测试适配器分别读取空快照和含一条经验的快照，核对检索记录、实际执行与宿主判定。原生入库和在线模型的文字经验效果仍需各自验证。
