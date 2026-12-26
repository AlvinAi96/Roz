# 规划 · 共用算法

## 模块职责

这里的函数负责几何计算。模型通过[已登记的规划工具](../single/README.md)使用它们，不能按文件名直接调用。

| 函数或类与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`plan_joint_path`](joint_path.py) | 先尝试关节直线插值，遇阻后搜索绕行路径 | 机器人模型、起点、目标关节角和采样间距 | 加密后的关节路径、规划方法和检查次数，或失败原因 |
| [`ObservedCollisionWorld`](obstacles.py) | 查找可能与机器人重叠的障碍 | 实测点云、机器人碰撞体和查询范围 | 邻近点、占用网格或碰撞记录 |
| [`current_scene`](scene.py) | 从当前深度图建立可见场景 | 最近的有效拍摄、相机标定和机器人模型 | 可查询的场景模型，保留未观测区域 |
| [`placement_candidates`](placement_geometry.py) | 拟合支撑面或容器开口 | 目的地和物体编号、`on` 或 `inside` | 候选支撑点或入口点及剩余间隙 |
| [`propose_relative_placement`](relative_placement.py) | 按物体相对位置选择桌面落点 | 同帧物体、参照物编号和相对关系 | 带方向的候选落点或证据不足的原因 |

这里的 `plan_joint_path` 返回关节路径。[单臂入口](../single/control.py) 负责保存可执行的计划并发放 `plan_id`。

[规划分类](../README.md) · [碰撞与放置检查](../../verification/common/README.md)
