# 主 Skill 维护

面向开发者。模型加载的是 [SKILL.md](SKILL.md) 正文。先读[扩展规范](../../../docs/extension-guide.md)与[六项模板](../../../docs/skill-standard.md)。

1. 从 [robot_skill](../../../src/roz/agent/skill.py) 查源码和安装位置，再看 [codex.py](../../../src/roz/agent/codex.py) 如何拼首轮输入。四套入口通过[加载器](../../../src/roz/benchmarks/__init__.py)组合主策略与当前基准补充。
2. 新增通用规则时写可观察的触发条件、应查的反馈及停止条件。例如遮挡时先补取观测，仍不可见则保留未知。特有字段和程序语法放在对应接口说明。
3. 修改后核对首轮文本、工具名和其他基准的输入差异。变更文件位置时同步 [pyproject.toml](../../../pyproject.toml)、加载器和本页。对照资料及历史经验不拼入默认提示词。
