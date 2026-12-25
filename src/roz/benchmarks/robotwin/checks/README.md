# RoboTwin 逐路点跟踪

[操作与声明](../README.md) · [阈值](tracking.py) · [控制器](../../../../roz_dual/control.py) · [下发循环](../../../../roz_dual/__main__.py)

Episode.handle 在发第一步前检查完整路点数，放置重规划后再检查剩余段。超出可用步数时不发该段，保留已执行步数。Control.tracking 在每次 submit 后，分别对左右臂的目标关节和实测关节做正运动学。位置误差为欧氏距离换算的毫米值，角度误差为相对旋转的度数。比较原始值，只在展示时舍入。

- 任一臂恰好 35 mm 且 20°，本规则允许继续。36 mm 或 21° 均触发。缺失、非有限值不能视为零，终止派发并交宿主排查。
- 左臂第 7 步偏离 42 mm、8° 时，模型收到 TRACKING_ERROR、STOP_SEGMENT、arm=left、executed_steps=7 和两项误差。当前段不再发第 8 步。仍有预算时根据新图和 tcp 实测位置重新规划。
- 宿主 events.jsonl 保留调用编号、双臂目标与实测反馈及越界证据。模型只读简化反馈。若同时达到原生步数上限，按上限关闭，不能再动作。

修改 MM、DEG 后同步本页、生成清单、test_checks.py 的等号与越界样例、test_dual.py 的实际下发次数和 test_dual_review.py 的收尾用例。
