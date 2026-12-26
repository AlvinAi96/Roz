# 按程序段执行

## 模块职责

把一次提交的程序放在隔离进程中执行。开跑前确认剩余步数是否足够，执行时逐个检查工具权限，结束后记录机器人实际走了几步。LIBERO-PRO、Robosuite 和桌面示例使用这套机制。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`program.py`](program.py) | 读取用户提交的代码、阶段编号和预计步数。 |
| [`runner.py`](runner.py) | 核对预算和前置条件，发放临时令牌，收回权限并记录执行结果。 |
| [`worker.py`](worker.py) | 向受限程序提供可用函数。程序每次调用工具都需携带本段令牌。 |
| [`catalog.py`](catalog.py) | 列出已实现的函数，按会话允许的信息和权限筛选工具说明。 |
| [`robot_api.py`](robot_api.py) | 将获准的函数名映射到控制器、感知服务或检查函数。 |
| [`failure_checkpoint.py`](failure_checkpoint.py) | 动作前暂存状态，失败时保存用于排查的快照。 |
| [`replay.py`](replay.py) | 在独立开发目录恢复快照，验证修改后的程序段。 |

## 跟一次闭爪

[策略入口](../policy/README.md) 收到 `execute`。`runner.py` 确认预算后启动 `worker.py`。程序里的 `gripper("close")` 传回宿主，`robot_api.py` 调用[夹爪工具](../../tools/action/single/gripper.py)。闭爪完成后返回实测开度，抓稳与否还要看新画面。

开发用快照不交给模型，恢复不会退回已消耗的预算。可用 `roz --help` 查看回放命令。

[程序段测试](../../../../tests/runtime/README.md) · [运行时](../README.md)
