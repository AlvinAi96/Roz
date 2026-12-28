# 从关节角算位置，从目标位置反求关节角

## 模块职责

已知各关节角，算出夹爪在哪里，叫正运动学。已知夹爪要去的位置和朝向，反推每个关节转多少，叫逆运动学。

| 脚本名称 | 负责做什么 |
|---|---|
| [hardware_fk.py](hardware_fk.py) | 读取机器人结构文件和关节读数，计算相机、手腕等部件的位置与朝向。 |
| [link_mesh.py](link_mesh.py) | 检查给定的点是否进入机器人零件内部。X5 用它判断手腕后折时外壳是否碰到前臂。 |
| [solver.py](solver.py) | 计算当前朝向与目标朝向的偏差，逐步调整关节角，寻找可行解。 |
| [pose_ik.py](pose_ik.py) | 把目标位姿换算到求解器的坐标系，调用逆解服务，再用正运动学核对结果。 |

## 从哪里调用

[单臂路径规划](../../tools/planning/single/control.py) 用逆解计算关节目标。[BEHAVIOR](../../benchmarks/behavior/backend.py) 和 [RoboDojo](../../benchmarks/robodojo/joint/geometry.py) 用正运动学确定部件位置。算出关节角后，还要另行检查路径和执行误差。

[函数索引](../README.md) · [规划测试](../../../../tests/tools/test_planning.py) · [相机标定测试](../../../../tests/native/test_camera_fk.py)
