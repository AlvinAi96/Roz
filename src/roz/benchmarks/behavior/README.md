# BEHAVIOR · R1 Pro 移动双臂

## 模块职责

R1 Pro 能移动底盘、调整躯干，也能用左右臂抓取物体。这里把模型选定的目标交给对应控制器，返回头部和双腕图像、关节读数与执行步数。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`spec.py`](spec.py) | 分开检查自检与计分实例，拒绝重复种子。 |
| [`adapter.py`](adapter.py) | 声明允许的观测和动作，要求每次操作只选择一个部件。 |
| [`bridge.py`](bridge.py) | 解析像素、区域和动作请求，调用控制器，返回实测位置和画面。 |
| [`checkpoint.py`](checkpoint.py) | 恢复 OmniGibson 场景、控制目标和指令里程，核对剩余步数。 |
| [`backend.py`](backend.py) | 配置物理夹持和移动速度，把底盘、躯干和手臂目标转成仿真控制指令。 |
| [`planner.py`](planner.py) | 在指定显卡上仅用机器人本体和实测关节规划，不读取场景地图。 |

[底盘、手指和相机的标定](../../robots/r1_pro.py)按 R1 Pro 的结构定义。环境只启动一个场景，左右臂均可操作。

## 跟一次抓取

[首次观察](checks/README.md)成功后，可以调整[底盘或躯干](../../tools/action/common/README.md)，再给[左臂或右臂](../../tools/action/multi/README.md)发送目标位姿。底盘位置由速度指令积分估计，移动后要用新图核对。

例如 `{"left":0}` 表示要求左夹爪闭合。返回的 `opening` 是实测值。夹爪还留有间隙，可能夹住了物体，也可能受阻。原生抓持判据只供[独立评分](../../../../scripts/behavior/episode.py)使用。

[配置](../../../../configs/behavior/tools.json) · [操作指引](../../skills/behavior/SKILL.md) · [运行](../../../../scripts/behavior/README.md) · [基准索引](../README.md)
