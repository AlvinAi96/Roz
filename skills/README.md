# 已验证技能

**扩展入口**　默认操作策略见[主 Skill 维护](../.agents/skills/robot-use/README.md)。只有通过入库验证的经验才在这里登记版本、适用条件和证据。修改后核对默认会话不加载经验。 见[扩展规范](../docs/extension-guide.md)。

这里保存经过独立入库对照的版本。每个版本包含可执行程序、适用条件和验证报告。运行目录、模型权重和原始回执留在本机。

| 技能 | 适用条件 | 证据 |
|---|---|---|
| [容器观测与 VLA 分段交还](observed-vla-basket-transfer/1.0.0/SKILL.md) | `libero-swap-can`、`OSC_POSE`、公开 RGB-D、SAM 3 和指定 π₀.₅ | [入库报告](observed-vla-basket-transfer/1.0.0/validation.json) |

在开发任务配置中显式设置 `task_prior: true`，把 `skill_library` 指向本目录的绝对路径。已启动的会话可用 `search_experience` 按任务和工具检索。宿主按硬件和任务条件筛选，读取时校验清单、程序和验证报告摘要。[检索与入库接口](../src/roz/memory/README.md)

技能内容、工具指南与在线加载规则见[全仓技能规范](../docs/skill-standard.md)。
