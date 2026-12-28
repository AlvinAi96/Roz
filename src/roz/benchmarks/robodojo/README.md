# RoboDojo · X5 双臂

## 模块职责

模型通过头部和两只手腕的相机定位物体。两条手臂可以同步移动，也可以各自调整夹爪。仿真器按实际执行的步数更新状态。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`spec.py`](spec.py) | 检查模型时限、宿主时限和等待动作的最长时间。 |
| [`checkpoint.py`](checkpoint.py) | 恢复 X5 双臂和场景。无法直接还原的形变场景可按已确认的动作重建。 |
| [`adapter.py`](adapter.py) | 核对测量、路径预检、左右臂和夹爪命令。动作只完成一部分时停止当前程序。 |

## 从哪里继续读

- [X5 本体](../../robots/x5.py)负责在法兰与夹爪中心之间转换位置。
- [joint](joint/README.md) 负责相机测量、路径规划、控制器和模型之间的数据传递。
- [场景检查](checks/README.md) 在启动前核对种子和布局，模型无法选择初态。
- [路径预检](../../tools/planning/multi/README.md) 比较不同手臂和姿态的预计步数。目标明确时直接移动。若已有多条安全路线，可按 [Skill 示例](../../skills/robodojo/SKILL.md) 在一次请求中试算并选择一条。试算与移动分别计入操作次数。
- [操作工具](../../tools/action/multi/README.md) 说明 `left`、`right`、夹爪和等待指令的参数。

## 为什么抓取前要看接下来的动作

X5 的末关节绕工具的局部 X 轴转动，夹持中心就在这条轴上。如果物体也要绕这条轴旋转，只转末关节就能保持夹持中心不动。两轴错开时，其他关节也要配合。实际能否转到目标姿态还要检查关节范围、腕部干涉和周围空间。见[装配验证](../../../../tests/native/robodojo_wrist.py)。

## 等待与观察

`{"hold":4}` 表示保持当前目标 4 步。它必须单独使用。若只剩 3 步，这次请求会被拒绝。

首帧和 `observe` 提供本次起始姿态 `home`。后续动作只附当前状态和反馈。程序里的 `call` 仍能读取完整的 `home`。

直接调用时，若规划或路径被拒、执行了 0 步，且三路图片与上一条回包完全相同，则只发送新状态和拒绝原因。可用 `observe` 传 `{"resend":true}` 补图。

修改适配器或控制程序后，运行 `python scripts/robodojo/run.py check`，核对[版本清单](../../../../scripts/robodojo/protocol/sensor_policy.json)。

[配置](../../../../configs/robodojo/tools.json) · [操作指引](../../skills/robodojo/SKILL.md) · [运行](../../../../scripts/robodojo/README.md) · [基准索引](../README.md)
