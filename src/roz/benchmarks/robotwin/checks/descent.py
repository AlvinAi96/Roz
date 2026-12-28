"""只检查闭爪竖直平移。看不清间隙时不推断接触，也不替模型决定何时放手。"""

from roz.checks.schema import Disposition, Rule

FIELDS = ("arm", "clearance_mm", "drop_mm", "executed_steps")
RULE = Rule(
    "DESCENT_CLEARANCE",
    "下发下降路点前",
    "闭爪多步平移",
    FIELDS,
    "下一路点的累计下降量超过两帧深度估算的可见间隙",
    "STOP_SEGMENT",
    Disposition.CONTINUE,
    "保持闭爪，复查对齐和支撑，再决定调整、松开或小步接触",
    operations=frozenset({"shift"}),
    fields=FIELDS,
)


def descent_stop(control, side, path, before, camera):
    """找首个可能挤压物体的路点。只有实际抵达它之前才发回执。"""
    import numpy as np
    from ..vision import visible_clearance

    if len(path) < 2 or before is None:
        return None
    arm = control.arms[side]
    q = control.read(side)
    tcp, rotation = arm.fk(q[:-1])
    if q[-1] >= 0.5 or rotation[2, 0] > -0.98:
        return None
    column = tuple(control.arms).index(side)
    positions = [arm.fk(np.split(row, len(control.arms))[column][:-1])[0] for row in path]
    if positions[-1][2] >= tcp[2] or any(
        np.linalg.norm(p[:2] - tcp[:2]) > 0.012 for p in positions
    ):
        return None
    gap = visible_clearance(before, camera, tcp, rotation, arm)
    if gap is None:
        return None
    for count, point in enumerate(positions):
        drop = float(tcp[2] - point[2])
        if drop > 0 and drop > gap:
            return RULE.event(
                arm=side,
                clearance_mm=round(gap * 1000, 2),
                drop_mm=round(drop * 1000, 2),
                executed_steps=count,
            )
    return None
