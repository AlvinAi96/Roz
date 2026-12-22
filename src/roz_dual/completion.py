"""双臂回合内的结束复核与独立持物收回。只依赖本体和公开的工具回执。"""

import numpy as np

from roz_manipulation.geometry import level_target

REVIEW = (
    "Check the requested final state against the current image. Select the applicable next action. "
    "Free pickup still held near pickup area or midline: use carry on the verified load. "
    "Relocation still in hand: deposit at a clear supported destination. "
    "Directed interaction uncertain: check the working axis with alignment and adjust. "
    "Never release unsupported loads or repeat a completed action. If verified or unsafe, finish."
)


class Review:
    """复核本身不发动作。一次复核占一次正常调用，再次结束立即封存。"""

    def __init__(self, control):
        self.home = control.state()
        self.used = False
        self.blocked = 0

    def before_finish(self, control, remaining):
        if (
            self.used
            or remaining < 1
            or not any(g < 0.5 for g in control.grips().values())
        ):
            return False
        self.used = True
        return True

    def feedback(self, info):
        if info.get("tracking_stop") or "rejected" in info:
            self.blocked += 1
            if self.blocked >= 2:
                info["replan"] = (
                    "Repeated motion failure. Use actual TCP, back out along a clear "
                    "approach, reobserve and preview a distinct grip, tilt or arm. "
                    "Consider a reachable handover. Do not repeat a blocked descent."
                )
        elif "feedback" in info:
            self.blocked = 0


def carry(control, home, side):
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
    for fraction in (1.0, 0.85, 0.7, 0.5):
        targets = {s: [] for s in sides}
        for s in active:
            xyz = now[s] + fraction * (goals[s] - now[s])
            arm = control.arms[s]
            _, rot = arm.fk(control.read(s)[:-1])
            yaw, tilt = level_target(arm, rot, xyz)
            targets[s] = [*xyz, yaw, grips[s], tilt]
        try:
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


def alignment(camera, pixels):
    """从当前深度反投影工具后部、作用端和目标，计算投影距离和横向误差。"""
    from .control import measure

    if camera is None or len(pixels) != 3:
        raise ValueError("请在当前画面选择工具后部、作用端、目标三个像素")
    points = measure(camera, pixels)
    if any(p is None for p in points):
        raise ValueError("存在无效深度，请换可见点")
    back, tip, target = np.asarray(points)
    axis = tip - back
    size = np.linalg.norm(axis)
    if size < 0.015:
        raise ValueError("工具选点过近，方向不可靠")
    axis /= size
    gap = float((target - tip) @ axis)
    lateral = target - tip - gap * axis
    return dict(
        axis=axis.round(4).tolist(),
        gap=round(gap, 4),
        tip_correction=lateral.round(4).tolist(),
        lateral_mm=round(float(np.linalg.norm(lateral) * 1000), 1),
    )
