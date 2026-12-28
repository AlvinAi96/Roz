# 运行时

## 模块职责

检查模型提交的请求，安排机器人动作，记录已经用掉的时间和步数。四套基准共用 [Policy](policy/README.md) 检查请求，交给 [Interface](policy/interface.py) 分派。不同环境保留各自的控制器和判分规则。

## 四套基准共用

| 脚本名称 | 负责做什么 |
|---|---|
| [`policy/`](policy/README.md) | 从首帧开始检查每条请求。工具直调和程序中的每次调用都经过同一个执行器。 |
| [`checkpoint/`](checkpoint/README.md) | 在动作前保存现场，按操作号恢复，保留已用预算。 |
| [`restricted.py`](restricted.py) | 解释一小部分 Python 语法，限制程序可调用的函数、内存和运算次数。 |

## 启动与关闭仿真进程

下面的脚本供桌面示例、Robosuite 和 LIBERO-PRO 管理本地进程。其他环境由各自的[评测脚本](../../../scripts/README.md)启动仿真。

| 脚本名称 | 负责做什么 |
|---|---|
| [`config.py`](config.py) | 校验任务、初态、渲染设备和预算。 |
| [`factory.py`](factory.py) | 创建仿真环境，连接感知和规划服务。 |
| [`host.py`](host.py) | 管理进程启动、模型运行和超时退出。 |
| [`processes.py`](processes.py) | 核对进程归属，只回收这次任务创建的进程。 |
| [`transport.py`](transport.py) | 开启本地通信端口和只读回放页面。 |

## 进程通信与控制步记账

| 脚本名称 | 负责做什么 |
|---|---|
| [`session.py`](session.py) | 保管本轮状态，执行控制指令，记录图像和真实步数。 |
| [`client.py`](client.py) | 向运行中的环境发请求，等待并检查回复。 |
| [`ipc.py`](ipc.py) | 在宿主接收请求，区分机器人操作和进程管理命令。 |
| [`access.py`](access.py) | 过滤模型可见的图像、状态和反馈。 |
| [`budget.py`](budget.py) | 累计已用时间、动作和程序次数，恢复现场时保留消耗。 |
| [`segments/`](segments/README.md) | 运行开发者手写的本地脚本，供命令行示例和固定程序测试使用。 |

## 跟一次请求

1. [模型通信](../agent/README.md) 收到请求，交给 [Policy.handle](policy/__init__.py)。
2. 想看一条 `move` 如何控制两臂，读[逐项执行](policy/operations.py)和 [RoboTwin](../benchmarks/robotwin/episode.py)。
3. 想看单臂动作如何扣步数，读 [LIBERO-PRO 操作](../benchmarks/libero/control.py)和[步数预算](budget.py)。

[运行时测试](../../../tests/runtime/README.md) · [运行记录](../records/README.md)
