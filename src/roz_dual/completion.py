"""双臂回合内的结束复核与独立持物收回。只依赖本体和公开的工具回执。"""

import numpy as np

from roz_manipulation.geometry import level_target

REVIEW = (
    "Final review: a close command alone does not prove a grasp. Check the image "
    "and instruction. For a lift with no destination, use carry to bring separate "
    "loads back toward the body with clearance. For relocation or contact work, "
    "check whether the item should rest at the destination with fingers open. "
    "Do not drop a load or disturb a verified result. For directed interaction "
    "check the working axis, lateral offset and gap. Correct if needed, otherwise finish."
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
