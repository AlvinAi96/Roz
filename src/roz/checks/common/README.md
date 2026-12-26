# 公共自动检查

[完整清单](../README.md) · [编写规范](../../../../docs/development/check-standard.md) · [四套入口](../../benchmarks/README.md)

| 规则及入口 | 输入来源和边界 | 涉及基准 |
|---|---|---|
| [权限](access.py) | 适配器、RobotBroker 和评测配置提供当前授权。未开放的操作返回 ACCESS_DENIED 和可用名。配置冲突返回 ACCESS_CONFIG_CONFLICT，模型不能改权限 | 全部 |
| [时间](budget.py) | 回合使用单调时钟。剩余秒数小于或等于零触发 DEADLINE_REACHED。在线调用前和控制器派发点检查，独立进程另有本地预算 | 全部 |
| [步数](budget.py) | 请求、剩余与预留均为非负整数。请求等于可用值时允许，超过时拒绝并返回 available_steps | LIBERO-PRO 的可计步请求、RoboTwin 路点与重规划后缀、RoboDojo 的 hold |
| [模型连接](model_stream.py) | ProductClient 在模型回合中记录最后调用编号、宿主回执和是否收到终态。未收终态就断开时记录 STREAM_LOST，禁止重放。工具内部连接失败单独处理 | 全部 |

授权、动作上限、预留步数和截止时间由评测协议及宿主确定。模型不能延长时间、借用回位预留或要求把断线当成功。恢复不退还消耗。已交给外部执行器的动作需由宿主核实执行状态，模型回执不能证明物理完成。

例如请求 6 步、余 7 步、预留 2 步时返回 REQUEST_TOO_LONG，可用 5 步。若此时时间已到，先按 DEADLINE_REACHED 暂停。BEHAVIOR 每次提交一个操作，桥接器没有整段步数输入，不声明这项预检。

改动后在根目录运行 `PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_checks.py'`，再运行 test_ipc.py、test_codex_policy.py 和四套基准的现场测试。更新 [registry.py](../registry.py)、受影响的 tools.json、当前策略摘要与生成清单。
