"""双臂持物操作。使用关节反馈、起始手位和当前相机标定。"""

import numpy as np

from roz.functions.geometry.object_pose import level_target
from roz.functions.geometry.view_projection import view_margin


def carry(control, home, side, camera=None):
    """按初始双手间距收回独立负载，整段预检，不改开度。"""
    sides = tuple(control.arms)
    active = sides if side == "both" else (side,)
    if side not in (*sides, "both"):
        raise ValueError("指定持物手 left、right 或 both")
    grips = control.grips()
    if any(grips[s] >= 0.5 for s in active):
        raise ValueError("持物手未闭合，先观察并确认抓取")
    if any(grips[s] < 0.5 for s in sides if s not in active):
        raise ValueError("另一手也已闭合，请确认负载关系并分别规划")
    now = control.state()
    goals = {}
    for s in active:
        x, y, z = home[s]
        goals[s] = np.array(
            [x / 3 if len(active) == 2 else x * 0.8, y / 2, max(z, now[s][2]) + 0.035]
        )
    candidates = [
        {s: now[s] + fraction * (goals[s] - now[s]) for s in active}
        for fraction in (1.0, 0.85, 0.7, 0.5)
    ]
    if camera is not None:
        # 同时照顾两只手。在画面内能容下夹爪时，优先保持原来的收回距离。
        def clipping(points):
            gaps = [
                control.arms[s].open_half_span - view_margin(camera, p) for s, p in points.items()
            ]
            return max(0.0, *gaps)

        candidates.sort(key=clipping)
    for points in candidates:
        targets = {s: [] for s in sides}
        try:
            for s, xyz in points.items():
                arm = control.arms[s]
                q = control.read(s)
                _, rot = arm.fk(q[:-1])
                yaw, tilt = level_target(arm, rot, xyz, max_tilt=120.0)
                targets[s] = [*xyz, yaw, float(q[-1]), tilt]
            return control.plan(targets)
        except ValueError:
            continue
    raise ValueError("持物收回路径不可达，请预检更短的移动")


def deposit(control, side, point):
    """以指定的末端释放点预检平移、下降和开爪。调用者先确认支撑与净空。"""
    if side not in control.arms or len(point) != 3 or not np.isfinite(point).all():
        raise ValueError("需指定一只手和有限的目标末端坐标")
    state = {s: control.read(s).copy() for s in control.arms}
    if state[side][-1] >= 0.5:
        raise ValueError("持物手尚未闭合")
    arm = control.arms[side]
    start, rot = arm.fk(state[side][:-1])
    if point[2] > start[2] + 0.005:
        raise ValueError("先提至目标上方的安全高度")
    path = []
    for xyz in ([point[0], point[1], start[2]], point):
        pos, _ = arm.fk(state[side][:-1])
        if np.linalg.norm(pos - xyz) < 0.002:
            continue
        yaw, tilt = level_target(arm, rot, xyz)
        targets = {s: [] for s in control.arms}
        targets[side] = [*xyz, yaw, float(state[side][-1]), tilt]
        segment = control.plan(targets, initial=state)
        for step in segment:
            state = dict(zip(control.arms, np.split(step, len(control.arms))))
            _, actual = arm.fk(state[side][:-1])
            if (actual @ rot.T)[2, 2] < 0.98:
                raise ValueError("持物倾角变化过大，请缩短移动")
        path.extend(segment)
    opened = {s: q.copy() for s, q in state.items()}
    opened[side][-1] = 1.0
    return path + [np.concatenate(list(opened.values()))]
