# 模型怎么知道该如何操作

## 模块职责

每次任务只加载两份指引。一份规定通用操作流程，另一份说明当前基准的相机和动作格式。例如运行 RoboTwin，只读 `common/SKILL.md` 和 `robotwin/SKILL.md`。

这里的 README 供开发者阅读。评测模型不会读取这页，也不会自动查找历史解法。

## 加载入口

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | `robot_skill` 根据基准名读取指定的操作指引，名称未登记或正文为空时报告错误。 |

## 各份指引写什么

| 适用范围 | 内容 |
|---|---|
| [四套共用](common/SKILL.md) | 根据本轮观测规划、执行、复查与结束任务。 |
| [LIBERO-PRO](libero/SKILL.md) | 用主相机和腕部图像抓放。测量不足时补拍，手动抓起后可重测并接续放置。 |
| [RoboTwin](robotwin/SKILL.md) | 选择左右臂和抓取点，试提后检查偏转，协调搬运与交接。 |
| [RoboDojo](robodojo/SKILL.md) | 用三路相机定位，按末端动作选抓法，检查路径、指距和到位误差。 |
| [BEHAVIOR](behavior/SKILL.md) | 移动底盘、调整躯干和操作左右臂。 |

## 修改指引

先读[编写模板](../../../docs/development/skill-standard.md)。如果指引依赖某个工具，在对应的 [tools.json](../../../configs/README.md) 中登记 `skill_requires`。新增基准时同步 [settings.py](../settings.py)、本页和[打包清单](../../../pyproject.toml)。

运行 `roz config robotwin` 查看实际加载的文件和可用操作。随后跑[权限测试](../../../tests/benchmarks/test_tool_permissions.py)。

[基准适配器](../benchmarks/README.md) · [工具目录](../tools/README.md) · [源码导航](../README.md)
