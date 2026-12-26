# 基准适配器

每套适配器说明硬件能力、参数格式、只读操作和停止条件。[加载器](__init__.py)核对臂型、能力与 [tools.json](../../../configs/README.md)，再组合[操作指引](../skills/README.md)。运行 `roz config <基准名>` 查看当前声明。

| 适配器 | 机器人 | 主要反馈 | 启动与复现 |
|---|---|---|---|
| [LIBERO-PRO](libero/README.md) | 单臂 | RGB-D、抓放证据、程序回执 | [脚本](../../../scripts/libero/README.md) |
| [RoboTwin](robotwin/README.md) | 双臂 | 头部相机、候选目标、跟踪误差 | [脚本](../../../scripts/robotwin/README.md) |
| [RoboDojo](robodojo/README.md) | 双臂 | 头部与双腕、夹指间距 | [脚本](../../../scripts/robodojo/README.md) |
| [BEHAVIOR](behavior/README.md) | 移动双臂 | 选点、底盘、躯干和手臂回执 | [脚本](../../../scripts/behavior/README.md) |

## 增加或调整一套基准

1. 在 [configs](../../../configs/README.md) 分开定义运行参数、任务和授权。在 [settings.py](../settings.py) 登记名称和校验要求。
2. 在同名包实现 `adapter.py`。共享计算放[函数库](../functions/README.md)，模型可调用的能力按[工具分类](../tools/README.md)组织，平台专属实现留在本包。
3. 新增 [Skill 补充](../skills/README.md)，给专属条件添加 `checks/` 和[测试](../../../tests/benchmarks/README.md)。更新[脚本清单](../../../scripts/README.md)和[打包配置](../../../pyproject.toml)。
4. 运行 `python -m roz.benchmarks` 和 `python -m roz.checks`，核对其他基准未获得新权限。详见[扩展清单](../../../docs/development/extension-guide.md)。
