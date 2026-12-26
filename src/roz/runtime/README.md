# 单臂运行时

[host.py](host.py) 监督进程和时间，[factory.py](factory.py) 按配置建会话，[session.py](session.py) 管理当前分支、状态和动作。其他基准的共用策略入口见 [policy](policy/README.md)。

| 想改的内容 | 入口 | 要保持的约束 |
|---|---|---|
| 能力与分派 | [catalog.py](catalog.py) · [robot_api.py](robot_api.py) | 声明、权限和实际调用一致，未开放的命令拒绝 |
| 输入与权限 | [access.py](access.py) · [ipc.py](ipc.py) | 首次观察前就限制数据来源。只向模型返回公开字段 |
| 短程序 | [runner.py](runner.py) · [restricted.py](restricted.py) · [worker.py](worker.py) | 验证前置条件和语法，在受限进程运行，记录逐步反馈 |
| 预算 | [budget.py](budget.py) | 先查时间，再查动作和预留步数。失败保留已消耗量 |
| 调试恢复 | [checkpoint.py](checkpoint.py) · [failure_checkpoint.py](failure_checkpoint.py) · [segment_replay.py](segment_replay.py) | 从已保存的状态开新分支，保留原分支和消耗 |

## 排错

从 [运行记录](../records/README.md) 找到失败程序。对照输入、前置检查、实际动作和结束条件。开发回放仅验证对应的动作前缀，正式评测从干净初态开始。检查点不交给模型。

修改后运行 [运行时](../../../tests/runtime/test_runtime.py)、[进程通信](../../../tests/runtime/test_ipc.py)、[失败回放](../../../tests/runtime/test_failure_replay.py)和[原生恢复](../../../tests/native/test_native_checkpoint.py)测试。
