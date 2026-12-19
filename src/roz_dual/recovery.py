"""单回合、分臂的试抓历史和精细释放保护。"""

import numpy as np
from .control import SIDES


class Recovery:
    def __init__(self):
        self.tried = {s: [] for s in SIDES}
        self.guard = {}
        self.clearance = {}
        self.pin = None
        self.offsets = {}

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

    def mark(self, points):
        """在无遮挡视角测量静止突出物的尖端和靠近基部的一点。"""
        self.pin = None
        p = np.asarray(points, float)
        if p.shape != (2, 3) or not np.isfinite(p).all():
            raise ValueError("需要两个可见点")
        tip, base = p
        length = np.linalg.norm(tip - base)
        if not 0.025 < length < 0.30:
            raise ValueError("量测长度异常，重选尖端与轴上点")
        self.pin = (tip, (tip - base) / length, length)
        return dict(
            tip=tip.tolist(), outward=self.pin[1].round(4).tolist(), length=round(float(length), 4)
        )

    def guide(self, control, side, points):
        """把开口对边中点绑到夹爪，沿观测轴生成接近点和穿入点。"""
        if self.pin is None or side not in SIDES or control.grips()[side] >= 0.5:
            raise ValueError("先标记静止轴并夹持移动件")
        tip, direction, length = self.pin
        tcp, rot = control.arms[side].fk(control.read(side)[:-1])
        if points:
            self.offsets.pop(side, None)
            p = np.asarray(points, float)
            if p.shape != (2, 3) or not np.isfinite(p).all():
                raise ValueError("需要开口对侧两个可见边缘")
            diameter = np.linalg.norm(p[1] - p[0])
            center = p.mean(axis=0)
            if not 0.015 < diameter < 0.18 or np.linalg.norm(center - tcp) > 0.20:
                raise ValueError("边缘跨度或持物偏移过大")
            self.offsets[side] = (rot.T @ (center - tcp), diameter)
        if side not in self.offsets:
            raise ValueError("请提供开口对边")
        local, diameter = self.offsets[side]
        center = tcp + rot @ local
        delta = tip - center
        depth = float(delta @ direction)
        lateral = float(np.linalg.norm(delta - depth * direction))
        approach = tcp + delta + 0.035 * direction
        into = tcp + delta - min(0.032, 0.5 * length) * direction
        return dict(
            estimated_center=center.round(4).tolist(),
            approach_tcp=approach.round(4).tolist(),
            insert_tcp=into.round(4).tolist(),
            depth=round(depth, 4),
            lateral=round(lateral, 4),
            aligned=bool(0.006 < depth < length and lateral < min(0.014, diameter * 0.3)),
            evidence="visible_pair" if points else "rigid_estimate",
        )

    def thread(self, control, side, points):
        """先在轴外对齐，再沿轴小步穿入。全段预检，夹爪保持闭合。"""
        estimate = self.guide(control, side, points)
        arm = control.arms[side]
        q = control.read(side)[:-1]
        start, rot = arm.fk(q)
        tip, direction, length = self.pin
        offset, _ = self.offsets[side]
        approach = tip + 0.033 * direction
        end = tip - min(0.03, 0.48 * length) * direction
        center = start + rot @ offset
        if np.linalg.norm(center - approach) > 0.18:
            raise ValueError("先移到接近点附近再穿入")
        from roz_manipulation.geometry import level_target

        failure = "穿入路径不可达"
        yaw, tilt = level_target(arm, rot, start)
        for angle in dict.fromkeys([tilt, min(75, tilt + 10), max(0, tilt - 10), 45, 60, 30]):
            state = {s: control.read(s).copy() for s in SIDES}
            path = []
            try:
                for i, target in enumerate([approach, *np.linspace(approach, end, 7)[1:]]):
                    goal = target - rot @ offset
                    for _ in range(4):
                        orient = arm.frame([*goal, yaw], angle)
                        if (orient[:, 1] @ rot[:, 1]) < 0:
                            orient[:, 1:] *= -1
                        goal = target - orient @ offset
                    cmd = {s: [] for s in SIDES}
                    cmd[side] = [*goal, yaw, 0, angle]
                    steps = control.plan(cmd, initial=state)
                    state = dict(zip(SIDES, np.split(steps[-1], 2)))
                    xyz, r = arm.fk(state[side][:-1])
                    if (
                        np.linalg.norm(xyz + r @ offset - target) > 0.005
                        or np.trace(rot.T @ r) < 2.78
                    ):
                        raise ValueError("穿入姿态变化过大")
                    path.extend(steps)
                    if i == 0:
                        estimate["approach_steps"] = len(path)
                return path, estimate
            except ValueError as exc:
                failure = str(exc)
        raise ValueError(failure)
