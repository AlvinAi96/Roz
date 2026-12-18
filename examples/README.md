# 运行示例

先从仓库首页的轻量会话开始。示例都通过实际 CLI 或会话 API 调用同一套运行层。

| 想看什么 | 从哪里开始 |
|---|---|
| 最短的受限 Python 调用 | [first_step.py](first_step.py) |
| 传统抓取、抬升检查、放置 | [can_to_basket.py](can_to_basket.py) |
| 冻结批次结构 | [evaluation-tabletop.json](evaluation-tabletop.json) |
| 固定策略与特权对照 | [reference/](reference/README.md) |
| 标定、规划、记忆等单项调试 | 对应的 `*_probe.py` |

固定程序展示怎样调用接口。要让 Agent 自己制定动作时，使用任务配置并检查观测权限。提供任务步骤的示例不得注入正式在线评测。程序的调用方式和结果见[首页](../README.md)。

在根目录激活虚拟环境后运行 `python -m unittest tests.test_task_config tests.test_evaluation`。预期轻量任务可启动，批次冻结和续跑保持原始结果。
