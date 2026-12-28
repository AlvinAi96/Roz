# RoboTwin · Aloha-AgileX 双臂

## 模块职责

这里接收头部相机图像和双臂关节读数，完成物体定位、左右臂运动和交接。模型根据画面决定何时结束，评测程序单独读取任务判定。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`spec.py`](spec.py) | 检查起始种子、调用次数和模型时限。 |
| [`adapter.py`](adapter.py) | 声明模型能用的观察、规划和操作命令，检查参数并限制调用次数。 |
| [`backend.py`](backend.py) | 启动 Clean 场景，读取指令和传感器，执行动作，保留独立评分依据。 |
| [`checkpoint.py`](checkpoint.py) | 恢复 PhysX、夹爪指令和相机缓存，继续调试一次动作。 |
| [`episode.py`](episode.py) | 处理一次工具请求，逐步下发动作，返回画面和跟踪偏差。 |
| [`objects.py`](objects.py) | 为同一帧中的物体分配编号，计算抓取和放置位置。移动后需要重新定位。 |
| [`vision.py`](vision.py) | 从深度图提取可见表面，跟踪选定像素，估计夹爪下方的空间。 |
| [`control.py`](control.py) | 为左右臂同步生成路径点，执行后核对目标位置与实际位置。 |
| [`completion.py`](completion.py) | 在结束前提示核对未解决的动作，衔接持物收回与释放。 |

[Aloha 本体](../../robots/aloha.py)根据关节角换算夹爪位置和朝向，并为目标位姿求逆解。

腕部向后折时，先检查前臂和腕部两个零件的凸包。省略倾角时，竖直姿态受阻会尝试其他倾角。显式指定倾角或途中路点不可行时，整段都不下发。这个检查无法排除环境中的障碍。

## 先试算，再移动

用 [`preview`](../../tools/planning/multi/README.md) 比较几组目标，得到可行路径的点数。再调 [`move`](../../tools/action/multi/README.md) 选定左臂或右臂。省略的手臂保持原位。位置用米，角度用度。

[动作暂停](checks/README.md)后，先看新画面和两手实际位置。

- `VISIBLE_WRIST_PATH` 估计手腕会穿过可见表面。双臂尚未移动，可以换一条路线。
- `VISIBLE_FINGER_SWEEP` 表示指尖可能扫到目标，沿夹爪方向直进也不可行。若改道成功，返回手臂 `via_arm` 和中转点 `via_xyz`。
- `TRACKING_ERROR` 表示手臂已偏离路径。
- `DESCENT_CLEARANCE` 表示下降量超过估计间隙。最后一步可能已缩短，夹爪仍闭合。

## 拿起后怎样收回

用 [`carry`](../../tools/action/multi/transport.py) 收回单件物品，或让双臂各拿一件。它根据相机标定估算夹爪离画面边缘有多远，优先选两手都看得见的行程。两手合拿一件时，改用同步的 `move`。

收回时保持夹爪指令和手腕倾角。工具可以估算夹爪是否出画，物品有没有滑动还要看新图。

普通放置后，若另一只手也在张开状态，`open` 和 `deposit` 会保持松爪一步再拍照。最后一次可用操作之后无法再取图，有余量时多保持一步。回执的 `settle_steps` 是实际保持步数，每步都计入预算。交接、跟踪异常和回合结束后都不会追加等待。

松爪和撤手也可能带动容器。再次放置前，可用 [`measure_rim`](../../tools/perception/common/README.md#robotwin) 在当前图像上重测圆形或椭圆形口沿。它只读当前深度，不能判断里面是否有空位。

[配置](../../../../configs/robotwin/tools.json) · [操作指引](../../skills/robotwin/SKILL.md) · [运行](../../../../scripts/robotwin/README.md) · [基准索引](../README.md)
