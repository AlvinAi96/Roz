"""同步路点与像素测量。只使用相机、机器人本体和 URDF 参数。"""

import numpy as np

from scipy.spatial.transform import Rotation, Slerp

from roz.benchmarks.robotwin.checks.tracking import tracking
from roz.tools.perception.common.depth import measure as measure
from roz.tools.planning.multi.preview import preview
from roz.robots.aloha import check_tilt, jaw_angles

SIDES = ("left", "right")
MAX_STEP_M = 0.025


def approach(control, camera, targets, path):
    """预览和执行使用同一条路径。指尖横扫时只尝试一次沿接近轴直进。"""
    from .checks.wrist import FINGERS, wrist_path

    notice = wrist_path(control, camera, targets, path)
    if not notice:
        return path, None, None
    if notice.rule != FINGERS:
        return [], notice, None
    side, via = notice.evidence["arm"], notice.evidence["via_xyz"]
    target = targets[side]
    start = control.arms[side].fk(control.read(side)[:-1])[0]
    offset = np.subtract(target[:3], via)
    if np.dot(via - start, offset) <= 0:
        return [], notice, None
    # 未指定倾角时，指尖检查只为已求得竖直解的手臂改道。
    pose = [*target[3:5], target[5] if len(target) == 6 else 0]
    middle = {**targets, side: [*via, *pose]}
    try:
        prefix = control.plan(middle)
        joints = dict(zip(SIDES, np.split(prefix[-1], 2)))
        # 同步张爪接近时，另一只手已到原终点，最后一段保持不动。
        end = {s: [] for s in SIDES}
        end[side] = [*target[:3], *pose]
        alternate = prefix + control.plan(end, initial=joints)
    except ValueError:
        return [], notice, None
    if wrist_path(control, camera, targets, alternate):
        return [], notice, None
    return alternate, None, {"via_xyz": via, "via_arm": side}


class Control:
    def __init__(self, arms, read):
        self.arms, self.read = arms, read

    def state(self):
        return {s: self.arms[s].fk(self.read(s)[:-1])[0].round(4).tolist() for s in SIDES}

    def grips(self):
        """归一化指令值。不能据此推断接触。"""
        return {s: round(float(self.read(s)[-1]), 3) for s in SIDES}

    def trial(self, side):
        """到达抓取位后原地闭合，再以相同朝向试提两小步。"""
        if side not in (*SIDES, "both"):
            raise ValueError("选择试提手臂")
        state = {s: self.read(s).copy() for s in SIDES}
        active = SIDES if side == "both" else (side,)
        for s in active:
            state[s][-1] = 0
        path = [np.concatenate(list(state.values()))]
        for _ in range(2):
            for s in active:
                q = state[s][:-1]
                arm = self.arms[s]
                p, r = arm.fk(q)
                p = p + [0, 0, 0.016]
                sol = arm.inverse(p, r, q) if arm.in_workspace(p) else None
                if (
                    sol is None
                    or not np.isfinite(sol).all()
                    or np.linalg.norm(arm.fk(sol)[1] - r) > 0.05
                ):
                    raise ValueError("试提路径不可达，调整姿态")
                state[s][:-1] = sol
            path.append(np.concatenate(list(state.values())))
        return path

    def open_hand(self, side):
        """普通放置完成后原位松开，不触碰另一只手。"""
        if side not in SIDES:
            raise ValueError("指定单只放置手")
        arms = {s: self.read(s).copy() for s in SIDES}
        if not all(np.isfinite(v).all() for v in arms.values()):
            raise ValueError("关节反馈无效")
        arms[side][-1] = 1.0
        return [np.concatenate(list(arms.values()))]

    def release(self, giver):
        """交接专用。只在双方都发过闭合指令时允许交出，仍需视觉验证。"""
        if giver not in SIDES:
            raise ValueError("指定交出手 giver")
        arms = {s: self.read(s).copy() for s in SIDES}
        if any(not np.isfinite(v).all() or v[-1] >= 0.5 for v in arms.values()):
            raise ValueError("交接双方先闭合并核实接收手抓持")
        arms[giver][-1] = 1.0
        return [np.concatenate(list(arms.values()))]

    def preview(self, candidates, camera=None):
        return preview(
            self, candidates, route=lambda goals, path: approach(self, camera, goals, path)
        )

    def planned_jaws(self, command, targets):
        """仅计算候选所指定手臂的末端姿态，不查询场景或发送动作。"""
        jaws = {}
        for side, goal in zip(SIDES, np.split(command, 2)):
            if targets[side]:
                _, rotation = self.arms[side].fk(goal[:-1])
                if angles := jaw_angles(rotation):
                    jaws[side] = angles
        return jaws

    def tracking(self, command, executed_steps=1):
        """根据实测关节计算误差，返回实际姿态和中断条件。"""
        report = {}
        stop = False
        for s, target in zip(SIDES, np.split(command, 2)):
            q = self.read(s)[:-1]
            p, r = self.arms[s].fk(q)
            goal, rot = self.arms[s].fk(target[:-1])
            err = float(np.linalg.norm(p - goal))
            angle = float(np.degrees(Rotation.from_matrix(r.T @ rot).magnitude()))
            report[s] = dict(
                xyz=p.round(4).tolist(),
                approach=r[:, 0].round(4).tolist(),
                requested_xyz=goal.round(4).tolist(),
                requested_approach=rot[:, 0].round(4).tolist(),
                error_mm=round(1000 * err, 2),
                error_deg=round(angle, 2),
                joints=q.round(5).tolist(),
                grip_command=float(target[-1]),
            )
            if target[-1] >= 0.5 and (angles := jaw_angles(r)):
                report[s]["jaw"] = angles
            if event := tracking(s, 1000 * err, angle, executed_steps):
                report[s]["incident"] = event.host()
                report[s]["receipt"] = event.public()
                stop = True
        return report, stop

    def plan(self, targets, *, initial=None):
        """仅用本体测量确定起点。全段预检，两臂都通过才提交。"""
        current = {s: (self.read(s) if initial is None else initial[s]).copy() for s in SIDES}
        goals = {}
        n = 1
        for s in SIDES:
            target = targets[s]
            if not isinstance(target, (list, tuple)):
                raise ValueError("每臂目标必须是数值列表")
            if not target:
                continue
            values = np.asarray(target)
            if (
                values.shape not in ((5,), (6,))
                or values.dtype.kind not in "iuf"
                or any(isinstance(v, bool) for v in target)
                or not np.isfinite(values).all()
            ):
                raise ValueError("每臂需要五个有限数，可附加倾角")
            x, y, z, yaw, grip = target[:5]
            tilt = target[5] if len(target) == 6 else None
            if not (-180 <= yaw <= 180 and 0 <= grip <= 1):
                raise ValueError("角度或夹爪开度超出范围")
            if tilt is not None:
                check_tilt(tilt)
                if tilt > 75 and (grip >= 0.5 or grip != current[s][-1]):
                    raise ValueError("大倾角只允许保持原来的闭爪指令")
            arm = self.arms[s]
            if not arm.in_workspace([x, y, z]):
                raise ValueError(s + " 目标超出工作区 " + getattr(arm, "bounds_hint", ""))
            start, rot = arm.fk(current[s][:-1])
            end = arm.solve(target[:4], current[s][:-1], tilt)
            _, goal_rot = arm.fk(end)
            # 空爪也分段。持物转向时同时约束朝向和位移。
            rotations = Rotation.from_matrix([rot, goal_rot])
            angle = (rotations[0].inv() * rotations[1]).magnitude()
            distance = np.linalg.norm(np.asarray(target[:3]) - start)
            carrying = current[s][-1] < 0.5
            turn = 10 if carrying else 18
            n = max(n, int(np.ceil(max(distance / MAX_STEP_M, angle / np.deg2rad(turn)))))
            goals[s] = (
                start,
                np.asarray(target[:3]),
                Slerp([0, 1], rotations),
                grip,
                end,
                carrying,
            )
        if not goals:
            raise ValueError("至少指定一只手")
        paths = {}
        for s, (start, goal, rotation, grip, end, carrying) in goals.items():
            q0 = current[s][:-1]
            q = q0
            path = []
            for i in range(1, n + 1):
                u = i / n
                rot = rotation(u).as_matrix()
                sol = end if n == 1 else self.arms[s].inverse(start + (goal - start) * u, rot, q)
                if sol is None:
                    raise ValueError(f"{s} 中间路点 {i}/{n} 不可达，尝试较短移动或调整倾角")
                # 两指对称的等价逆解可能造成持物时腕部突然翻转。
                if carrying:
                    actual = self.arms[s].fk(sol)[1]
                    if Rotation.from_matrix(actual.T @ rot).magnitude() > np.deg2rad(5):
                        raise ValueError(f"{s} 持物姿态不连续，请分段转向")
                # 移动途中保留原夹爪状态，到位后单独开合。
                path.append(np.r_[sol, current[s][-1]])
                q = sol
            paths[s] = path
        commands = [
            np.concatenate([paths[s][i] if s in paths else current[s] for s in SIDES])
            for i in range(n)
        ]
        final = commands[-1].copy()
        width = len(current["left"])
        for j, s in enumerate(SIDES):
            if s in goals:
                final[(j + 1) * width - 1] = goals[s][3]
        if not np.array_equal(final, commands[-1]):
            if n == 1 and all(np.linalg.norm(v[0] - v[1]) < 0.005 for v in goals.values()):
                commands[-1] = final
            else:
                commands.append(final)
        if not np.isfinite(commands).all():
            raise ValueError("非有限关节目标")
        return commands
