# 检查 · 单臂

## 模块职责

本目录为单臂试提和搬运提供持物证据。模型通过 [`check_grasp`](../common/grasp_check.py) 等入口核对结果，不能直接调用下表中的内部函数。

| 函数与源码 | 用途 | 输入 | 输出 |
|---|---|---|---|
| [`prior_surface_evidence`](payload_evidence.py) | 对照早先可见表面 | 采样点、标定帧、误差余量，可选掩码 | 标出净空或与原表面一致的点掩码 |
| [`rim_evidence`](payload_evidence.py) | 提取可见口沿证据 | 抬升核对记录、物体候选和几何特征 | 抬升前的夹爪系口沿点、帧编号和核对记录，或空值 |
| [`lift_surface_matches`](payload_evidence.py) | 检查试提前后哪些点随动 | 抬升记录、世界系和局部点、待查点 | 匹配的表面点掩码 |
| [`CarrySurfaceHistory.corroborate`](payload_evidence.py) | 用多次观测交叉核对 | 抬升记录、邻近点和当前位置 | 已确认的点 |
| [`trial_mask_matches`](payload_evidence.py) | 核对试提候选覆盖范围 | 试提特征、机器人模型和采样点 | 候选内的点掩码 |
| [`moved_trial_surface`](payload_evidence.py) | 从运动前后定位随动表面 | 动作、坐标点、待查点，可选场景 | 有随动证据的点掩码 |
| [`original_mask_matches`](payload_evidence.py) | 对照最初选定的目标 | 原候选、机器人模型、世界系点 | 原始掩码匹配结果 |
| [`trial_closing_surface`](payload_evidence.py) | 筛选闭爪区域内的接触表面 | 试提特征、点云、机器人模型和位置 | 同时满足几何与观测条件的点掩码 |

[检查分类](../README.md) · [试提实现](../../action/single/trial_lift.py)
