# 按程序段执行

## 模块职责

这里执行开发者用 `roz exec` 提交的固定脚本，供桌面示例、Robosuite 和单臂手工调试。在线模型统一由[公共策略](../policy/README.md)执行。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`program.py`](program.py) | 读取用户提交的代码、阶段编号和预计步数。 |
| [`runner.py`](runner.py) | 核对预算和前置条件，管理临时令牌，隔离进程日志。 |
| [`worker.py`](worker.py) | 运行获准的函数，返回结果或可供模型修正的简短错误。 |
| [`failure_checkpoint.py`](failure_checkpoint.py) | 动作前暂存状态，失败时保存用于排查的快照。 |
| [`replay.py`](replay.py) | 在独立开发目录恢复快照，验证修改后的程序段。 |

## 程序报错时看哪里

受限程序只把结果和简短诊断写入 `artifacts/segments/<编号>/`。例如，程序读取了不存在的 `plan_id`，模型会看到 `KeyError: 'plan_id'`。

原始进程输出和启动错误保存在 `private/segments/<编号>/`，供开发者排查。不要把这里的文件拼入模型回执。

## 跟一次闭爪

手工执行固定脚本时，`runner.py` 确认预算后启动 `worker.py`。脚本中的 `gripper("close")` 传回宿主，[控制器](../../benchmarks/libero/control.py)调用[夹爪工具](../../tools/action/single/gripper.py)。

开发用快照不交给模型，恢复不会退回已消耗的预算。用[检查点入口](../checkpoint/README.md)查看已保存的段号，试跑修改后的程序。

[程序段测试](../../../../tests/runtime/README.md) · [运行时](../README.md)
