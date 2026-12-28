# LIBERO-PRO · Panda 单臂

## 模块职责

把一项公开操作翻译成单臂测量、规划或控制命令。四套基准都通过 [Operations](../../runtime/policy/operations.py) 逐项执行。这里处理 Panda 的关节、相机和 MuJoCo 状态。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [spec.py](spec.py) | 检查 RGB-D 权限、调用次数、控制步和存档开关。 |
| [tasks.py](tasks.py) | 读取任务清单，核对初态和控制器。 |
| [adapter.py](adapter.py) | 按当前权限登记操作，限制批量查询，定义何时暂停程序。 |
| [prompts.py](prompts.py) | 列出已开放操作的参数和单位。 |
| [policy.py](policy.py) | 启动公共策略。Bridge 每次传一项操作，返回公开数据和图像。 |
| [queries.py](queries.py) | 缩短规划结果，去掉同一回执内重复的标定。 |
| [catalog.py](catalog.py) | 给工具目录提供名称、类别和用途。 |
| [control.py](control.py) | 在仿真进程复核权限，调用相应工具，读回动作后的状态。 |
| [backend.py](backend.py) | 加载 MuJoCo 场景，执行控制步，采集画面，供宿主独立判分。 |
| [checkpoint.py](checkpoint.py) | 记录动作前的现场，在独立调试目录恢复状态、观测编号和预算。 |

## 跟一次闭爪

`tool` 可以直接传 `{"op":"gripper","command":"close"}`。在 `execute` 中，写 `result = call({"op":"gripper","command":"close"})`。

两者都由适配器拆出操作名和参数，经 Bridge 交给[夹爪工具](../../tools/action/single/gripper.py)。这算一次操作。夹爪实际走了几步看 `actual_steps`，动作后的画面编号看 `after.obs_id`。夹爪闭合后还有可能空抓，需要看新画面或做[抓取检查](../../tools/verification/common/grasp_check.py)。

[参数](../../../../configs/libero/run.json) · [操作指引](../../skills/libero/SKILL.md) · [检查](checks/README.md) · [运行](../../../../scripts/libero/README.md) · [基准索引](../README.md)
