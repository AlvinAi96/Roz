"""单回合、分臂的试抓历史和精细释放保护。"""

import numpy as np
from .control import SIDES


class Recovery:
    def __init__(self):
        self.tried = {s: [] for s in SIDES}
        self.guard = {}
        self.clearance = {}

    def rank(self, side, rows, floor):
        """物体移开后旧位置自动失效。仅对同位置同角度尝试降权。"""
        ranked = []
        for score, pose, width in rows:
            x, y, z, yaw = pose
            repeated = sum(
                np.linalg.norm(np.subtract([x, y], old[:2])) < 0.018
                and abs((yaw - old[3] + 90) % 180 - 90) < 20
                for old in self.tried[side]
            )
            ranked.append(
                (
                    score - repeated,
                    dict(pose=[x, y, max(z, floor), yaw], width=width, tried=int(repeated)),
                )
            )
        return [r for _, r in sorted(ranked, key=lambda p: -p[0])[:2]]

    def remember(self, control, side):
        """记录真实执行位置和夹爪轴，不以闭合指令推断抓持。"""
        for s in SIDES:
            if side not in (s, "both"):
                continue
            xyz, r = control.arms[s].fk(control.read(s)[:-1])
            self.tried[s].append([*xyz, np.degrees(np.arctan2(r[1, 1], r[0, 1]))])

    def check(self, args, control, step):
        """精细关系必须用当前位置的对齐证据，移动后过期。"""
        side = args.get("side")
        if args.get("relation") in ("through", "insert"):
            if side not in SIDES:
                raise ValueError("指定精细操作手臂")
            self.guard[side] = args["relation"]
        for s in SIDES:
            if s not in self.guard:
                continue
            target = args.get(s) or []
            opening = (
                args["op"] == "open"
                and side == s
                or args["op"] == "move"
                and len(target) >= 5
                and target[4] > 0.5
                or args["op"] == "place"
                and side == s
                or args["op"] == "release"
                and args.get("giver") == s
            )
            if opening and control.grips()[s] < 0.5:
                if self.clearance.get(s) != step:
                    raise ValueError("缺少当前开口对齐证据，先 align 或换视角复核")
                if args["op"] != "open":
                    raise ValueError("仅允许原位 open")
