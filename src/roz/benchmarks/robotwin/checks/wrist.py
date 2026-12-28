"""用当前深度图检查张爪时的腕部路径和下探前的指尖横扫。"""

from roz.checks.schema import Disposition, Rule

FIELDS = ("arm", "waypoint", "wrist_xyz", "executed_steps")
RULE = Rule(
    "VISIBLE_WRIST_PATH",
    "空爪移动前",
    "张爪路径",
    FIELDS,
    "连续两次采样均有多个可见点落在腕部内部",
    "STOP_SEGMENT",
    Disposition.CONTINUE,
    "腕部路径与当前可见表面重叠。未移动，换接近方向或用较高的中转点，再核对画面",
    operations=frozenset({"move", "preview"}),
    fields=FIELDS,
)


SWEEP_FIELDS = ("arm", "waypoint", "via_xyz", "executed_steps")
FINGERS = Rule(
    "VISIBLE_FINGER_SWEEP",
    "张爪下探前",
    "指尖路径",
    SWEEP_FIELDS,
    "指尖可能横扫两指之间的可见表面，换路后仍无法安全下探",
    "STOP_SEGMENT",
    Disposition.CONTINUE,
    "指尖可能撞到目标，未移动。换接近方向或重新定位",
    operations=RULE.operations,
    fields=SWEEP_FIELDS,
)


def _sweep(arm, side, samples, points, target, start):
    """只考虑竖直向下、全程张爪的单手接近。推、放、转运都保留原意。"""
    import numpy as np

    if target[4] != start[-1] or (len(target) == 6 and target[5] != 0):
        return None
    tcp, rot = arm.fk(samples[-1])
    origin, _ = arm.fk(start[:-1])
    if origin[2] - tcp[2] <= arm.fingertip_reach:
        return None
    if np.linalg.norm(rot[:, 0] + [0, 0, 1]) * arm.bias > arm.ik_tolerance:
        return None
    # 只保留到位后本应处在两指之间的表面。无需识别物体或读取分割标签。
    x, y, z = ((points - tcp) @ rot).T
    region = points[
        (abs(x) < arm.fingertip_reach)
        & (abs(y) < arm.open_half_gap)
        & (abs(z) < arm.finger_half_width)
    ]
    if len(region) < 8:
        return None
    previous = False
    for i, q in enumerate(samples):
        position, axes = arm.fk(q)
        x, y, z = ((region - position) @ axes).T
        inside = (
            (x >= 0)
            & (x < arm.fingertip_reach)
            & (abs(y) >= arm.open_half_gap)
            & (abs(y) < arm.open_half_span)
            & (abs(z) < arm.finger_half_width)
        )
        overlap = np.count_nonzero(inside) >= 8
        if previous and overlap:
            height = np.quantile(region[:, 2], 0.98) + arm.fingertip_reach
            via = [*target[:2], round(float(height), 4)]
            return FINGERS.event(arm=side, waypoint=(i - 1) // 2 + 1, via_xyz=via, executed_steps=0)
        previous = overlap
    return None


def wrist_path(control, camera, targets, path):
    """同一帧上试算候选和复核实发路径。不读取场景、分割结果或接触状态。"""
    if camera is None or len(path) < 2:
        return None
    if any(not hasattr(arm, "wrist_center") for arm in control.arms.values()):
        return None
    import numpy as np
    from scipy.spatial import cKDTree
    from ..control import SIDES
    from ..vision import surface_points

    starts = []
    routes = {}
    for side, commands in zip(SIDES, np.split(np.asarray(path), 2, axis=1)):
        arm = control.arms[side]
        q = control.read(side)
        start = arm.wrist_center(q[:-1])
        starts.append((start, arm.hand_radius))
        if q[-1] < 0.99:
            continue
        # 到位后可能有单独的闭爪指令，只检查张爪时经过的路段。
        joints = commands[commands[:, -1] >= 0.99, :-1]
        if len(joints) < 2 or np.all(joints == q[:-1]):
            continue
        # 平移步长可达 25 mm。补查关节中点，避免薄表面只落在一个路点上。
        mid = (np.vstack([q[:-1], joints[:-1]]) + joints) / 2
        samples = np.stack((mid, joints), axis=1).reshape(-1, joints.shape[1])
        centers = np.array([arm.wrist_center(row) for row in samples])
        if np.any(np.linalg.norm(centers - start, axis=1) > arm.hand_radius - arm.wrist_radius):
            routes[side] = centers, samples, q
    if not routes:
        return None
    points = surface_points(camera, tolerance_mm=15)
    if points is None:
        return None
    # 去掉两只手最初占据的空间，避免把自己的影像当作障碍。
    for start, radius in starts:
        points = points[np.linalg.norm(points - start, axis=1) > radius]
    if not len(points):
        return None
    tree = cKDTree(points)
    for side, (centers, samples, start) in routes.items():
        radius = control.arms[side].wrist_radius
        overlap = tree.query_ball_point(centers, radius, return_length=True) >= 8
        sustained = np.flatnonzero(overlap[1:] & overlap[:-1])
        if sustained.size:
            i = int(sustained[0])
            return RULE.event(
                arm=side,
                waypoint=i // 2 + 1,
                wrist_xyz=centers[i].round(4).tolist(),
                executed_steps=0,
            )
        if targets[side] and sum(bool(t) for t in targets.values()) == 1:
            return _sweep(control.arms[side], side, samples, points, targets[side], start)
