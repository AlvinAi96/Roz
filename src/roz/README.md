# 源码导航

命令从 [cli.py](cli.py) 进入。四套评测用独立的[启动脚本](../../scripts/README.md)，共用配置、模型接口和权限检查。

```text
configs → settings.py → benchmarks/<基准>/adapter.py
                             ↓
主 Skill + 本套补充 + 已授权操作 → 模型
                             ↓
         直接调用 / 批量查询 / 受限程序
                             ↓
       参数与预算检查 → 机器人执行 → 新观测
                             ↓
                模型结束 → 独立判分
```

| 想看什么 | 从这里读 |
|---|---|
| 模型、任务与预算 | [用户配置](../../configs/README.md) · [加载和校验](settings.py) |
| 每套模型实际能用什么 | [适配器](benchmarks/README.md) · [Skill](skills/README.md) |
| 怎样向模型发图、接收请求 | [模型会话](agent/README.md) · [混合策略](runtime/policy/README.md) |
| 工具与计算实现 | [四类工具](tools/README.md) · [内部函数](functions/README.md) |
| 何时拒绝或停止 | [检查清单](checks/README.md) · [公用规则](checks/common/README.md) |
| 怎样执行、记录、回放 | [运行时](runtime/README.md) · [仿真环境](envs/README.md) · [记录](records/README.md) · [回放页](web/README.md) |
| 怎样冻结单臂评测 | [评测计划](eval/README.md) |
| 仅用于显式对照的经验库 | [经验与准入](memory/README.md) |

跟一次双臂调用，可以从 [RoboTwin 启动](../../scripts/robotwin/run.py) 进入 [请求校验](benchmarks/robotwin/adapter.py)，再看 [Episode.handle](benchmarks/robotwin/episode.py) 如何把反馈交还模型。

[新增能力](../../docs/development/extension-guide.md) · [开发完成后的信息检查](../../docs/development/information-access.md) · [回归测试](../../tests/README.md)
