"""只检查闭爪竖直平移。看不清间隙时不推断接触，也不替模型决定何时放手。"""

from math import dist
from roz.checks.schema import Disposition, Rule

MAX_DRIFT = 0.012
FIELDS = ("arm", "clearance_mm", "drop_mm", "executed_steps")
RULE = Rule(
    "DESCENT_CLEARANCE",
    "下发下降路点前",
    "闭爪多步平移",
    FIELDS,
    "原路点的累计下降量超过两帧深度估算的可见间隙",
    "STOP_SEGMENT",
    Disposition.CONTINUE,
    "保持闭爪，复查对齐和支撑，再决定调整、松开或小步接触",
    operations=frozenset({"shift"}),
    fields=FIELDS,
)


def _shorten(previous, blocked, pose, tcp, rotation, gap):
    """在相邻的两组关节目标间二分，每次用正运动学重新计算实际目标高度。"""
    low, high = previous, blocked
    # 持物步长不超过 25 mm。二分 12 次后的关节区间只剩原来的 1/4096。
    for _ in range(12):
        mid = (low + high) * 0.5
        xyz, rot = pose(mid)
        if (
            tcp[2] - xyz[2] <= gap
            and dist(xyz[:2], tcp[:2]) <= MAX_DRIFT
            and (rot @ rotation.T)[2, 2] >= 0.98
        ):
            low = mid
        else:
            high = mid
    return None if low is previous else low


def limit_descent(control, side, path, before, camera):
    """返回允许下发的路点和走完这段后应发的回执。原计划保持不变。"""
    import numpy as np
    from ..vision import visible_clearance

    if len(path) < 2 or before is None:
        return path, None
    arm = control.arms[side]
    q = control.read(side)
    tcp, rotation = arm.fk(q[:-1])
    if q[-1] >= 0.5 or rotation[2, 0] > -0.98:
        return path, None
    column = tuple(control.arms).index(side)

    def pose(row):
        return arm.fk(np.split(row, len(control.arms))[column][:-1])

    positions = [pose(row)[0] for row in path]
    if positions[-1][2] >= tcp[2] or any(dist(p[:2], tcp[:2]) > MAX_DRIFT for p in positions):
        return path, None
    gap = visible_clearance(before, camera, tcp, rotation, arm)
    if gap is None:
        return path, None
    for count, point in enumerate(positions):
        drop = float(tcp[2] - point[2])
        if drop > 0 and drop > gap:
            allowed = path[:count]
            # 整步丢弃会让释放高度随路点间距变化。只在两个已规划路点之间缩短。
            if count and tcp[2] - positions[count - 1][2] < gap:
                last = _shorten(path[count - 1], path[count], pose, tcp, rotation, gap)
                if last is not None:
                    allowed.append(last)
            return allowed, RULE.event(
                arm=side,
                clearance_mm=round(gap * 1000, 2),
                drop_mm=round(drop * 1000, 2),
                executed_steps=len(allowed),
            )
    return path, None
