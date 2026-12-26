# 从请求到机器人动作

## 模块职责

模型选了一个工具，谁决定这次能不能调用、还可以走几步、失败后留下什么记录？这些事情由运行时负责。

下表的会话管理供 LIBERO-PRO、Robosuite 和桌面示例使用。三套双臂基准通过 [policy](policy/README.md) 接收请求，各自的[适配器](../benchmarks/README.md)负责执行。

## 启动和关闭一个任务

| 脚本名称 | 负责做什么 |
|---|---|
| [`config.py`](config.py) | 把任务配置转换成启动参数，在创建仿真进程前选好渲染设备。 |
| [`factory.py`](factory.py) | 根据参数创建仿真环境和会话，连接已启用的感知或规划服务。 |
| [`host.py`](host.py) | 监督环境初始化、等待模型和退出，记录超时发生在哪个阶段。 |
| [`processes.py`](processes.py) | 退出时核对进程身份，只清理本次任务启动的进程。 |
| [`transport.py`](transport.py) | 随任务启动或关闭本机通信接口和只读页面。 |

## 从模型请求找到执行代码

| 脚本名称 | 负责做什么 |
|---|---|
| [`client.py`](client.py) | 向本机运行程序发送一条请求并等待回复，连接中断时不自动重发。 |
| [`ipc.py`](ipc.py) | 接收本机请求，分开检查管理命令和程序中的工具调用。 |
| [`access.py`](access.py) | 根据授权过滤图像、状态和反馈，隔离原生评分和私有数据。 |
| [`catalog.py`](catalog.py) | 列出当前会话可以使用的工具及所需参数。 |
| [`robot_api.py`](robot_api.py) | 把获准的工具名分派到具体函数，拒绝未登记的操作。 |
| [`session.py`](session.py) | 保管当前任务状态。按顺序执行控制指令，记录观测和真实步数。 |
| [`budget.py`](budget.py) | 累计时间、动作和程序消耗。恢复仿真状态时保留已消耗的预算。 |

## 让一段程序执行多个动作

| 脚本名称 | 负责做什么 |
|---|---|
| [`program.py`](program.py) | 读取短程序和阶段说明，整理成一次执行请求。 |
| [`runner.py`](runner.py) | 检查预计步数和执行条件，安排运行，记录停止位置。 |
| [`worker.py`](worker.py) | 在独立进程运行这一段程序，凭本段授权请求工具。 |
| [`restricted.py`](restricted.py) | 解释允许的 Python 语法，阻止导入其他模块、读写文件或启动进程。 |

## 复现失败现场

| 脚本名称 | 负责做什么 |
|---|---|
| [`checkpoint.py`](checkpoint.py) | 在开发模式下保存或恢复仿真状态，并检查当前执行分支。 |
| [`failure_checkpoint.py`](failure_checkpoint.py) | 动作前暂存现场，只为失败片段保存私有快照。 |
| [`segment_replay.py`](segment_replay.py) | 在新的开发目录恢复快照，重试一段程序，保留原记录。 |

## 跟一次调用

以单臂闭爪为例。短程序请求 `gripper("close")`，`robot_api.py` 找到[夹爪工具](../tools/action/single/gripper.py)。它通过 `session.step` 逐步发送指令、读取夹爪开度并扣减预算。夹爪停止后，是否抓住物体还要看[抓取检查](../tools/verification/common/grasp_check.py)。

[运行时测试](../../../tests/runtime/README.md) · [失败回放测试](../../../tests/runtime/test_failure_replay.py) · [运行记录](../records/README.md)
