# 四套基准怎么接入 Roz

## 模块职责

基准适配器把模型发来的请求翻译成各自仿真器能执行的指令。比如同样是夹爪闭合，在 RoboDojo 使用 `left_grip`，在 BEHAVIOR 则给 `left` 传数字 `0`。参数由当前基准检查。

四套入口都先调用 [Policy.run](../runtime/policy/__init__.py)，模型请求都经过 `Policy.handle`。每个目录里的 `spec.py` 检查运行参数，`adapter.py` 声明可用操作和控制器所需的格式。机械结构和安装参数见[机器人本体](../robots/README.md)。

## 共用脚本

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | 把机器人能力、可用工具、操作指引和检查规则组合在一起。配置要求了尚未实现的能力时会报错。 |
| [`__main__.py`](__main__.py) | 从配置中列出每套基准实际开放的命令、工具和检查，无需启动模型或仿真。 |

## 基准入口

| 机器人与适配器 | 主要观测和动作 |
|---|---|
| [LIBERO-PRO · Panda](libero/README.md) | 主相机和腕部图像，单臂定位与抓放。 |
| [RoboTwin · Aloha-AgileX](robotwin/README.md) | 头部相机，双臂协作、放置与交接。 |
| [RoboDojo · X5](robodojo/README.md) | 头部与双腕相机，左右臂同步定位、调节夹爪。 |
| [BEHAVIOR · R1 Pro](behavior/README.md) | 头部与双腕相机，移动底盘、调整躯干、操作双臂。 |

## 核对一次配置

在仓库根目录执行 `roz config robotwin`。将显示的工具与 [tools.json](../../../configs/robotwin/tools.json) 对照。要一次查看四套声明，运行 `python -m roz.benchmarks`。

增加基准时，按[扩展说明](../../../docs/development/extension-guide.md)登记任务、工具和检查，再补[操作指引](../skills/README.md)、[启动脚本](../../../scripts/README.md)和[隔离测试](../../../tests/benchmarks/README.md)。

[工具目录](../tools/README.md) · [评测说明](../../../docs/benchmarks/README.md) · [源码导航](../README.md)
