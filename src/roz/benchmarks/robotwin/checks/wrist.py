"""移动前用当前深度图检查张开夹爪后方的腕部，不能据此保证整条路径无碰撞。"""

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


def wrist_path(control, camera, path):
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
            routes[side] = centers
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
    for side, centers in routes.items():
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
