# 工具调用

先读当前会话的操作清单。下列操作以 LIBERO-PRO 关节控制为例。其他基准的接口见[适配器](../../src/roz/benchmarks/README.md)。

| 要解决的问题 | 操作 | 继续前看什么 |
|---|---|---|
| 目标在哪里 | `capture`、`measure`、`measure_region` | 相机、候选框、有效深度和时间 |
| 是哪个物体 | `inspect_candidate`、`select_target` | 颜色、形状、相邻物体和空间关系 |
| 从哪里接近 | `grasp_candidates`、`plan_motion` | 夹爪宽度、姿态、可达性和路径余量 |
| 实际移动 | `execute_joint_path`、`gripper` | 实际步数、关节跟踪和夹爪开度 |
| 是否抓稳 | `check_grasp` | 试提前后物体是否随动 |
| 放在哪里 | `placement_candidates` | 容器开口或支撑面，及持物所需余量 |
| 是否放好 | `check_place` | 松爪后两次独立观测中的位置和稳定性 |

## 放置核验

```python
result = call({
    "op": "check_place",
    "first_id": first_id,
    "after_id": after_id,
    "reference_id": reference_id,
    "relation_kind": "inside"
})
```

`first_id` 和 `after_id` 是两次松爪后观测中的物体候选。`reference_id` 是目的地候选。三个值都来自当前会话。容器用 `inside`，支撑面用 `on`。相同画面不能作为两次证据。

## 双臂怎样选方案

[RoboDojo](../../src/roz/benchmarks/robodojo/joint/README.md) 可以用同一帧的测量结果生成两个候选姿态。这里的 `a` 和 `b` 是左右手各自的目标，包含位置和四元数。

```python
result = call({"preview": [{"left": a}, {"right": b}]})["paths"]
```

看每组的规划状态和预计步数，再根据画面检查路径。RoboTwin 使用 [`op=preview`](../../src/roz/tools/planning/multi/README.md)，返回路点数。

## 何时重新看图

- 画面未变且需要多处独立测量，合并为只读批量查询。
- 只依赖已知参数或数值反馈的连续动作，放在一段短程序中。
- 接触、遮挡、目标身份变化或动作被截断，先把控制权交还模型。

[实现目录](../../src/roz/tools/README.md) · [观测边界](../development/information-access.md) · [混合策略](../development/policy-standard.md)
