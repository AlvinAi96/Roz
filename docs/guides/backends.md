# 单臂仿真环境

`roz backends` 列出常用环境、机械臂、夹爪和控制器。运行时以[环境注册表](../../src/roz/envs/registry.py)为准。双臂和移动操作见[各基准入口](../../scripts/README.md)。

| 环境 | 用途 | 例子 |
|---|---|---|
| tabletop | 轻量接口测试，无物理仿真 | `tabletop` |
| Robosuite | Panda 或 UR5e 抓取和堆叠，两种本体均配 PandaGripper | `robosuite-lift`、`robosuite-ur5e-stack-joint` |
| LIBERO-PRO | Panda 执行语言任务 | `libero-tomato`、`libero-task:libero_10:0:joint` |

## 选控制器

- `OSC_POSE` 接收末端增量。Robosuite 使用不带 `-joint` 的名称。
- `JOINT_POSITION` 接收关节目标。执行 `execute_joint_path` 需要这个控制器。
- 切换控制器要重新确认动作维度、单位和限位。同一场景换控制器仍按相同初态检查开发集重叠。

## 选 LIBERO 任务

格式为 `libero-task:<套件>:<任务编号>:<osc 或 joint>`。编号按上游任务表，从 0 开始。`seed` 是该任务发布的初态索引，范围 0–49，越界拒绝。

`libero-swap-can` 和 `libero-swap-can-joint` 均来自 `libero_object_swap`。复现时对照[本轮清单](../../configs/libero/tasks.json)核对套件、BDDL、初态和控制器。

## 读结果

策略只看允许的观测与机器人反馈。末端到位、夹爪闭合、原生任务通过分别记录。物体真值和原生任务判据留在仿真与评分侧。[信息边界](../development/information-access.md)
