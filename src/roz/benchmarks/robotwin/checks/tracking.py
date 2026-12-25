"""比较未舍入的 FK 跟踪误差。缺测禁止继续派发。"""

import math
from roz.checks.schema import Disposition, Rule

MM, DEG = 35, 20
RULE = Rule(
    "TRACKING_ERROR",
    "每个路点后",
    "双臂运动",
    ("arm", "error_mm", "error_deg", "executed_steps"),
    f"任一臂误差超过 {MM} mm 或 {DEG}°",
    "STOP_SEGMENT",
    Disposition.CONTINUE,
    "结合新画面和实测位姿重新规划",
    operations=frozenset(
        {"move", "release", "open", "shift", "place", "trial", "carry", "deposit"}
    ),
    fields=("arm", "error_mm", "error_deg", "executed_steps"),
)


def tracking(arm, error_mm, error_deg, executed_steps):
    if arm not in ("left", "right") or type(executed_steps) is not int or executed_steps < 1:
        raise ValueError("缺少臂名或已执行步数")
    if any(
        type(n) not in (float, int) or not math.isfinite(n) or n < 0 for n in (error_mm, error_deg)
    ):
        raise ValueError("跟踪反馈缺失或无效，停止派发")
    if error_mm > MM or error_deg > DEG:
        return RULE.event(
            arm=arm,
            error_mm=error_mm,
            error_deg=error_deg,
            executed_steps=executed_steps,
            limits=[MM, DEG],
        )
    return None
