# 会话与执行测试

## 模块职责

检查程序从提交到执行的过程，覆盖会话隔离、预算、异常和恢复。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行会话、程序执行、预算和检查点恢复测试。
python -m unittest discover -s tests/runtime -v

# 单独检查运行时的预算扣减、状态恢复和宿主控制。
python -m unittest discover -s tests/runtime -p 'test_runtime.py' -v
```

| 文件 | 核对内容 |
|---|---|
| [test_accounting.py](test_accounting.py) | 模拟强制终止和末行损坏，核对步数与账本 |
| [test_capture_resolution.py](test_capture_resolution.py) | 拒绝超范围图像尺寸，检查未触发渲染 |
| [test_checkpoints.py](test_checkpoints.py) | 核对三套双臂接口的预算、信息隔离、相同初态和恢复后的关节 |
| [test_database.py](test_database.py) | 对照 SQLite、事件导出、分支与程序调用记录 |
| [test_failure_replay.py](test_failure_replay.py) | 恢复失败程序段，核对预算、原画面和测量编号，拒绝未来帧和篡改的点云 |
| [test_host.py](test_host.py) | 启停独立宿主，验证空闲超时和主动结束 |
| [test_ipc.py](test_ipc.py) | 模拟工作进程断开，避免重复下发已发送动作 |
| [test_processes.py](test_processes.py) | 终止子进程，检查同一任务派生的进程能被回收 |
| [test_redaction.py](test_redaction.py) | 用虚构凭据核对四套策略回执、模型归档、事件、SQLite 和本地回放页，确认用量与费用不变 |
| [test_runtime.py](test_runtime.py) | 向真实会话提交程序，核对前后置条件、预算和动作 |
| [test_session_boundaries.py](test_session_boundaries.py) | 检查停止与恢复、模型回执和进程日志隔离 |
| [test_task_config.py](test_task_config.py) | 解析四份练习 YAML，核对程序和开发记录的相对路径，启动两个桌面会话并运行示例 |
| [test_threaded_backend.py](test_threaded_backend.py) | 检查后端线程归属、调用顺序和异常传递 |

[返回测试导航](../README.md)
