# 模型请求与执行

## 模块职责

四套基准共用 `Policy.run` 启动模型会话。`Policy.handle` 检查请求，`Interface.dispatch` 交给当前基准的控制器。模型可以直接量一个点，也可以写短程序，按量测值决定下一步。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | 发送首帧，核对图像、命令、参数、计划和预算。 |
| [`protocol.py`](protocol.py) | 整理模型回执，按适配器声明省去重复的参考值和未变化的图片。 |
| [`interface.py`](interface.py) | 声明模型命令，核对只读工具清单，分派四套基准的请求。 |
| [`operations.py`](operations.py) | 检查每次操作的参数和剩余次数，遇到中止条件就交还控制权。 |
| [`program.py`](program.py) | 在隔离进程里解释短程序。每次 `call` 都回到宿主检查和执行。 |
| [`images.py`](images.py) | 把允许发送的相机图像存成无损 PNG。 |
| [`replay.py`](replay.py) | 用保存的公开回执复演短程序。若操作或参数不同，立即停止。 |

## 一次请求算几步

例如一段程序先移到物体上方，再闭合夹爪。模型提交了 1 次请求，控制器收到了 2 个操作。实际仿真步数还取决于移动距离和夹爪行程。

- RoboTwin、RoboDojo、BEHAVIOR 的 `requests` 计外层请求，`used` 计提交给控制器的操作。每段最多 6 次操作。
- LIBERO-PRO 的[适配器](../../benchmarks/libero/README.md)将动作交给[程序段执行器](../segments/README.md)。执行前检查估步和授权，执行后按实际步数结算。

## 复演程序

逐项操作保留每次 `call` 的回执，可用下面的命令复演。按整段执行的本地会话请用[原生检查点](../checkpoint/README.md)。

把 `RUN` 设为本次运行目录，在 `policy-events.jsonl` 中找 `execute` 对应的 `request` 编号。

```bash
# 用已记录的回执复演第 3 号请求，检查程序产生的动作是否与原记录一致。
python -m roz.runtime.policy.replay "$RUN" 3
```

加 `--code proposed.py` 可以检查分支逻辑。回放只验证已记录的动作。想看改动后机器人实际会怎么动，用[检查点](../checkpoint/README.md)在新目录启动仿真。

[混合策略](../../../../docs/development/policy-standard.md) · [运行时](../README.md) · [测试](../../../../tests/agent/test_hybrid.py)
