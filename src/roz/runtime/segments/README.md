# 命令行脚本执行

## 模块职责

这里处理开发者从[命令行](../../../../docs/guides/api.md)提交的固定脚本。`roz exec` 读取 Python 文件，`roz execute` 读取单段 JSON。可用于桌面示例、Robosuite 和单臂手工调试。

要查模型写的短程序，请看[统一执行器](../policy/operations.py)。四套评测的 `robot(command="execute", ...)` 都在那里逐项调用工具。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`program.py`](program.py) | 读取用户提交的代码、阶段编号和预计步数。 |
| [`runner.py`](runner.py) | 核对预算和前置条件，管理临时令牌，隔离进程日志。 |
| [`worker.py`](worker.py) | 在独立进程运行脚本，按权限开放工具函数。 |
| [`failure_checkpoint.py`](failure_checkpoint.py) | 动作前暂存状态，失败时保存用于排查的快照。 |
| [`replay.py`](replay.py) | 在独立开发目录恢复快照，验证修改后的程序段。 |

## 程序报错时看哪里

打开运行目录下的 `artifacts/segments/<编号>/`。先查 `result.json` 中的程序状态和子任务判定，再用 `request.json` 和 `program.py` 核对本次提交的参数和代码。

原始进程输出和启动错误保存在 `private/segments/<编号>/`，供开发者排查。不要把这里的文件拼入模型回执。

## 跟一次闭爪

手工执行固定脚本时，`runner.py` 确认预算后启动 `worker.py`。脚本中的 `gripper("close")` 传回宿主，[控制器](../../benchmarks/libero/control.py)调用[夹爪工具](../../tools/action/single/gripper.py)。

开发用快照不交给模型，恢复不会退回已消耗的预算。用[检查点入口](../checkpoint/README.md)查看已保存的段号，试跑修改后的程序。

[程序段测试](../../../../tests/runtime/README.md) · [运行时](../README.md)
