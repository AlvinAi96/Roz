# 按程序段执行

## 模块职责

把一次提交的程序放在隔离进程中执行。开跑前确认剩余步数是否足够，执行时逐个检查工具权限，结束后记录机器人实际走了几步。LIBERO-PRO、Robosuite 和桌面示例使用这套机制。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`program.py`](program.py) | 读取用户提交的代码、阶段编号和预计步数。 |
| [`runner.py`](runner.py) | 核对预算和前置条件，管理临时令牌，隔离进程日志。 |
| [`worker.py`](worker.py) | 运行获准的函数，返回结果或可供模型修正的简短错误。 |
| [`catalog.py`](catalog.py) | 列出已实现的函数，按会话允许的信息和权限筛选工具说明。 |
| [`robot_api.py`](robot_api.py) | 将获准的函数名映射到控制器、感知服务或检查函数。 |
| [`failure_checkpoint.py`](failure_checkpoint.py) | 动作前暂存状态，失败时保存用于排查的快照。 |
| [`evidence.py`](evidence.py) | 恢复原程序引用的画面、测量编号和目标。排除动作后的证据。 |
| [`replay.py`](replay.py) | 在独立开发目录恢复快照，验证修改后的程序段。 |

## 程序报错时看哪里

受限程序只把结果和简短诊断写入 `artifacts/segments/<编号>/`。例如，程序读取了不存在的 `plan_id`，模型会看到 `KeyError: 'plan_id'`。

原始进程输出和启动错误保存在 `private/segments/<编号>/`，供开发者排查。不要把这里的文件拼入模型回执。

## 跟一次闭爪

[策略入口](../policy/README.md) 收到 `execute`。`runner.py` 确认预算后启动 `worker.py`。程序里的 `gripper("close")` 传回宿主，`robot_api.py` 调用[夹爪工具](../../tools/action/single/gripper.py)。闭爪完成后返回实测开度，抓稳与否还要看新画面。

开发用快照不交给模型，恢复不会退回已消耗的预算。用[检查点入口](../checkpoint/README.md)查看已保存的段号，试跑修改后的程序。

[程序段测试](../../../../tests/runtime/README.md) · [运行时](../README.md)
