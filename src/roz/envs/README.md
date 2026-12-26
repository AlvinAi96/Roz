# 本地仿真环境

## 模块职责

为桌面示例、Robosuite 和 LIBERO-PRO 创建环境。上层代码只需请求观测、执行一步或保存现场。本地物理环境目前用单臂，`Backend` 接口本身没有规定臂数。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | 根据环境名、初态和步数上限创建可执行的环境。 |
| [`base.py`](base.py) | 定义观测、执行、判定、存档、恢复和关闭环境所需的方法。 |
| [`registry.py`](registry.py) | 登记本地环境、机器人和控制器，校验初态并绑定程序执行接口。 |
| [`tabletop.py`](tabletop.py) | 在 CPU 上用固定规则更新夹爪和物体状态，适合检查命令和记录。 |
| [`robosuite.py`](robosuite.py) | 在 MuJoCo 中控制 Panda 或 UR5e，采集画面和关节读数。 |
| [`kinematics.py`](kinematics.py) | 在独立的 MuJoCo 数据中计算运动学。涉及场景的检查需要额外权限。 |
| [`threaded.py`](threaded.py) | 把仿真操作交给创建渲染环境的线程，避免跨线程读写。 |

## 四套评测的仿真入口

- [LIBERO-PRO](../benchmarks/libero/backend.py) 通过这里的 `create_backend` 创建单臂环境。
- [RoboTwin](../benchmarks/robotwin/backend.py) 直接启动 SAPIEN 场景，控制 Aloha 双臂。
- [RoboDojo](../benchmarks/robodojo/joint/deploy.py) 连接 Isaac Sim 和 X5 双臂控制器。
- [BEHAVIOR](../benchmarks/behavior/backend.py) 连接 OmniGibson，控制底盘、躯干和双臂。

`roz backends` 列出本地环境，`python -m scripts.benchmarks` 列出全部评测任务数量。

[机器人本体](../robots/README.md) · [适配器](../benchmarks/README.md) · [原生测试](../../../tests/native/README.md)
