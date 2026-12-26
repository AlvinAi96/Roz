# 规划

## 模块职责

判断目标是否可达，生成候选位姿或轨迹。执行动作请转到[操作](../action/README.md)。

- [`single`](single/README.md) 为一条机械臂求逆解、筛抓取点、规划接近和搬运路径。
- [`multi`](multi/README.md) 试算一侧或两侧的路径，报告路径点数或拒绝原因。
- [`common`](common/README.md) 用共享的几何和路径算法计算支撑区、障碍和落点。

预检通过只覆盖已检查的约束。真实跟踪和接触仍要看执行回执。

[工具总览](../README.md) · [扩展规范](../../../../docs/development/extension-guide.md)
