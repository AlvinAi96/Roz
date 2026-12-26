# 仿真环境

## 模块职责

执行一次“移动夹爪”时，谁负责让机器人动起来，再取回图像和关节读数？对于桌面示例、Robosuite 和 LIBERO-PRO，这一步由 `envs` 负责。

这里定义了统一的[环境接口](base.py)。当前注册的物理仿真环境使用单臂。三套双臂基准沿用各自的仿真器和启动程序，入口见下表。

| 想运行什么 | 仿真入口 |
|---|---|
| 轻量桌面示例 | [tabletop.py](tabletop.py) 用固定规则更新状态，适合第一次试跑。 |
| Robosuite | [robosuite.py](robosuite.py) 在 MuJoCo 中控制 Panda 或 UR5e。 |
| LIBERO-PRO | [libero_pro.py](libero_pro.py) 加载任务和指定初态，控制 Panda。 |
| RoboTwin | [backend.py](../benchmarks/robotwin/backend.py) 启动 SAPIEN 场景，向双臂发送动作。 |
| RoboDojo | [deploy.py](../benchmarks/robodojo/joint/deploy.py) 在 Isaac Sim 中连接 X5 双臂和策略。 |
| BEHAVIOR | [single_env.py](../benchmarks/behavior/single_env.py) 在 OmniGibson 中控制底盘、躯干和双臂。 |

## 本目录的脚本

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | `create_backend` 根据名称、初态编号和步数上限创建环境。 |
| [base.py](base.py) | 列出环境需要提供的功能，包括观测、执行一步、保存与恢复状态、检查和关闭。 |
| [registry.py](registry.py) | 列出支持的任务、机器人和控制器。只查清单时无需启动仿真。 |
| [tabletop.py](tabletop.py) | 在 CPU 上测试动作、记录和回放流程，不模拟物理接触。 |
| [robosuite.py](robosuite.py) | 加载抓取、堆叠等场景，把控制指令交给 Robosuite。 |
| [libero_pro.py](libero_pro.py) | 读取语言任务和发布的初始状态，执行动作并提供原生判分。 |
| [threaded.py](threaded.py) | 在创建仿真环境的同一线程中执行动作和渲染图像。 |
| [kinematics.py](kinematics.py) | 用单独的 MuJoCo 数据计算位姿和碰撞，避免改动正在运行的场景。 |
| [robot_kinematics.py](robot_kinematics.py) | 仅根据机器人结构和关节读数计算末端位置，检查机械臂是否碰到自身。 |
| [arm_chain.py](arm_chain.py) | 按关节顺序整理转轴、长度和转动范围，供求解器计算关节角。 |

## 跟一次调用

运行 `roz backends` 查看这里注册的环境。想查全部四套评测，请看[基准入口](../benchmarks/README.md)。

以 `tabletop` 为例，[启动代码](../runtime/factory.py) 调用 `create_backend`，得到 `Tabletop` 实例。[会话](../runtime/session.py) 通过 `observe()` 读取状态，通过 `step(action)` 执行一步并取回新状态。

## 新增环境

1. 按 [Backend](base.py) 实现环境接口，在 [registry.py](registry.py) 登记并接入 [create_backend](__init__.py)。
2. 先检查一步动作前后的图像、单位、关节顺序和步数，再测试同一初态回放。无法恢复时明确报错。
3. 核对[模型可用信息](../../../docs/development/information-access.md)。评分数据和检查点仅供运行程序使用。

[环境与控制器](../../../docs/guides/backends.md) · [原生测试](../../../tests/native/README.md) · [源码导航](../README.md)
