"""X5 仿真。先为双臂规划，再验证和执行前缀。"""

import copy
import math
import numpy as np
from .base import vector
from roz.robots.x5 import PAD_DEPTH, TOOL_LENGTH, jaw_center, shift, wrist_overlap
from roz.tools.planning.multi.preview import preview_steps

ARMS = ("left", "right")
CAP = 20
STEP = 0.05
TRANSIT_STEP = 0.08
POSITION_MM = 12
ANGLE_DEG = 6


def parse(cmd):
    if (
        not isinstance(cmd, dict)
        or not cmd
        or cmd.keys() - {"left", "right", "left_grip", "right_grip", "hold"}
    ):
        raise ValueError("未知动作字段")
    if "hold" in cmd:
        if len(cmd) != 1 or type(cmd["hold"]) is not int or not 1 <= cmd["hold"] <= CAP:
            raise ValueError("hold 需单独使用，取值 1 至 20")
        return cmd
    out = {}
    for side in ARMS:
        if side in cmd:
            x = vector(cmd[side], 7).astype(float)
            n = np.linalg.norm(x[3:])
            if abs(n - 1) > 0.01 or np.max(abs(x[:3])) > 5:
                raise ValueError("位姿或四元数无效")
            x[3:] /= n
            out[side] = x.tolist()
        key = side + "_grip"
        if key in cmd:
            if type(cmd[key]) not in (int, float) or not 0 <= cmd[key] <= 1:
                raise ValueError("开度需在 0 到 1")
            out[key] = float(cmd[key])
    return out


def error(goal, actual):
    a, b = np.asarray(goal), np.asarray(actual)
    ratio = abs(a[3:] @ b[3:]) / (np.linalg.norm(a[3:]) * np.linalg.norm(b[3:]))
    return [
        round(float(np.linalg.norm(a[:3] - b[:3]) * 1000), 3),
        round(math.degrees(2 * math.acos(np.clip(ratio, 0, 1))), 3),
    ]


def off_target(errors):
    return any(mm > POSITION_MM or deg > ANGLE_DEG for mm, deg in errors.values())


def low_progress(start, goal, actual):
    """小步平移时，横向滑动不计入沿指令方向的进度。输入均为夹持中心。"""
    mm, angle = error(start, goal)
    if not 3 <= mm <= POSITION_MM or angle > ANGLE_DEG:
        return None
    origin = np.asarray(start[:3])
    axis = np.asarray(goal[:3]) - origin
    travel = np.asarray(actual[:3]) - origin
    fraction = float((travel @ axis) / (axis @ axis))
    if fraction < 0.25:
        return dict(requested_mm=mm, advanced_mm=round(mm * fraction, 3))


def sweep_violation(start, target, points):
    """以夹持中心的起终点为参照，检查本次要发出的关节路径。"""
    axis = target - start
    relative = points - start
    fraction = np.clip((relative @ axis) / max(axis @ axis, 1e-12), 0, 1)
    detour = np.linalg.norm(relative - fraction[:, None] * axis, axis=1).max()
    dip = max(0.0, min(start[2], target[2]) - points[:, 2].min())
    if dip > 2 * PAD_DEPTH or detour > TOOL_LENGTH:
        return dict(dip_mm=round(1000 * float(dip), 1), detour_mm=round(1000 * float(detour), 1))


def transit_ticks(count):
    """下标从 1 开始。两端各保留两步，只压缩中间的等弧长采样。"""
    middle = count - 4
    if middle <= 0:
        return np.arange(1, count + 1)
    steps = math.ceil(middle * STEP / TRANSIT_STEP)
    return np.r_[1, np.linspace(2, count - 2, steps + 1), count - 1, count]


def resample(paths, *, transit=False):
    # 以累计最大轴变化参数化，保证每相邻目标之间的各轴变化有界。
    seq = {}
    for side, q in paths.items():
        dist = np.r_[0.0, np.cumsum(np.max(abs(np.diff(q, axis=0)), axis=1))]
        seq[side] = dist
    count = max([1] + [int(math.ceil(s[-1] / STEP)) for s in seq.values()])
    if count > 250:
        raise ValueError("path_too_long")
    samples = transit_ticks(count) if transit else np.arange(1, count + 1)
    bound = TRANSIT_STEP if transit else STEP
    result = {}
    for side, q in paths.items():
        s = seq[side]
        ticks = np.linspace(0, s[-1], count + 1)[1:]
        y = np.column_stack([np.interp(ticks, s, v) for v in q.T])
        if len(samples) < count:
            # 在同一条已采样轨迹上同步调整两臂的时序。夹爪指令尚未加入。
            base = np.arange(1, count + 1)
            y = np.column_stack([np.interp(samples, base, v) for v in y.T])
        if np.max(abs(np.diff(np.vstack([q[0], y]), axis=0))) > bound + 1e-6:
            raise ValueError("jump")
        result[side] = y
    return len(samples) if paths else 0, result


class Motion:
    def __init__(self, env):
        self.env = env
        self.rm = env.robot_manager
        self.robots = {s: self.rm.get_robot_by_arm_name(s + "_arm") for s in ARMS}
        self.grip = None
        self.departure = {}
        self.leaving = True

    def feedback(self):
        from roz.functions.kinematics.hardware_fk import as_pose

        return {s: as_pose(self.link(s, r.ee_link_name)) for s, r in self.robots.items()}

    def link(self, side, name, joints=None):
        from roz.functions.kinematics.hardware_fk import fk, from_pose

        r = self.robots[side]
        readings = self.rm.get_joint(r)[0] if joints is None else joints
        q = dict(zip(r.arm_joints_name, readings, strict=True))
        return from_pose(r.entity_origin_pose) @ fk(r.urdf_path, r.base_link, name, q)

    def fingers(self):
        return {
            s: np.asarray(self.rm.get_end_effector_real_val(r)[0]).tolist()
            for s, r in self.robots.items()
        }

    def open_for_transit(self, paths):
        """仅当所有要移动的手都已发全开指令，且两指实测接近全开。"""
        if not paths or any(self.grip[s] < 0.999 for s in paths):
            return False
        fingers = self.fingers()
        return all(min(fingers[s]) >= 0.9 * self.robots[s].gripper_scale[1] for s in paths)

    def _solve(self, side, start, goal):
        r = self.robots[side]
        planner = self.rm.planner[r.robot_name]
        # 只有显式要求回到本轮首帧姿态时，才用实测关节角消除逆解歧义。
        initial = self.home[side][0]
        if self._home_target(side, goal) and np.max(abs(start - initial)) > STEP:
            sol = planner.plan_joint(start, initial.copy())
            if sol.get("status") == "Success" and sol.get("position") is not None:
                return sol
        return planner.plan_path(start, goal, real_robot_pose=copy.deepcopy(r.entity_origin_pose))

    def check_prefix(self, side, measured_pose, goal, path):
        """从同帧的实测法兰位姿出发，只检查即将下发的采样点。"""
        robot = self.robots[side]
        origin = np.asarray(shift(measured_pose)[:3])
        target = np.asarray(shift(goal)[:3])
        samples = []
        for i, q in enumerate(path[:CAP]):
            # 较长控制步补查中点，保持预检的关节采样间隔不超过 STEP。
            if i and np.max(abs(q - path[i - 1])) > STEP + 1e-6:
                samples.append((q + path[i - 1]) / 2)
            samples.append(q)
        if any(wrist_overlap(robot.urdf_path, q) for q in samples):
            return dict(wrist_overlap=True)
        points = [jaw_center(self.link(side, robot.ee_link_name, q)) for q in samples]
        return sweep_violation(origin, target, np.asarray(points))

    def _remember_departure(self, cmd, info, last):
        # 只记离开首帧、首次到位前的空爪动作。执行过夹爪指令即停止记录。
        if not self.leaving or "hold" in cmd:
            return
        self.leaving = False
        if info["status"] not in ("complete", "partial") or info["jaw_steps_done"]:
            return
        if not self.open_for_transit(ARMS):
            return
        for s, r in self.robots.items():
            if s in cmd:
                joints = np.array(self.rm.get_joint(r)[0], float)
                self.departure[s] = joints, last["pose"][s].copy()
        self.leaving = info["status"] == "partial"

    def _home_target(self, side, goal):
        mm, deg = error(shift(goal), shift(self.home[side][1]))
        return mm <= 1 and deg <= 0.1

    def _can_return(self, cmd, s, start):
        if s not in self.departure or cmd.keys() - set(ARMS):
            return False
        if not self.open_for_transit(ARMS):
            return False
        if not all(self._home_target(side, goal) for side, goal in cmd.items()):
            return False
        return np.max(abs(start - self.departure[s][0])) > STEP

    def preview(self, candidates, state):
        """只读同帧传感器。候选不改初始参考，不保存轨迹供后续执行。"""
        trial = copy.copy(self)
        return preview_steps(lambda target: trial.plan(target, state), candidates)

    def plan(self, cmd, state):
        cmd = parse(cmd)
        start = {s: np.array(self.rm.get_joint(r)[0], float) for s, r in self.robots.items()}
        if self.grip is None:
            self.grip = {s: float(np.clip(state[s + "_ee_joint_state"][0], 0, 1)) for s in ARMS}
            self.home = {s: (start[s].copy(), state[s + "_ee_pose"].copy()) for s in ARMS}
        return self._route(cmd, state, start)

    def _route(self, cmd, state, start, via=None):
        """只在直接归位被拒时试算一次中转，另一只手保持原位。"""
        paths = {}
        for s, r in self.robots.items():
            if s not in cmd or (via and via != s):
                continue
            if via:
                planner = self.rm.planner[r.robot_name]
                sol = planner.plan_joint(start[s], self.departure[s][0].copy())
            else:
                sol = self._solve(s, start[s], cmd[s])
            if sol.get("status") != "Success" or sol.get("position") is None:
                return [], dict(status="plan_rejected", arm=s, executed=0)
            q = np.asarray(sol["position"], float)
            if q.ndim != 2 or q.shape[1] != 6 or not len(q) or not np.isfinite(q).all():
                raise RuntimeError("invalid trajectory")
            asset = self.rm.robot_key[self.rm.robot_list.index(r)]
            lim = asset.data.joint_pos_limits[0][r.arm_joint_indices].cpu().numpy()
            q = np.vstack([start[s], q])
            if (
                (q < lim[:, 0] - 0.0001).any()
                or (q > lim[:, 1] + 0.0001).any()
                or np.max(abs(np.diff(q, axis=0))) > 0.45
            ):
                return [], dict(status="path_rejected", arm=s, executed=0)
            paths[s] = q
        try:
            n, arms = resample(paths, transit=self.open_for_transit(paths))
        except ValueError as e:
            return [], dict(status=str(e), executed=0)
        for s, path in arms.items():
            origin = state[s + "_ee_pose"]
            violation = self.check_prefix(s, origin, cmd[s], path)
            if via and not violation:
                violation = self.check_prefix(s, origin, self.departure[s][1], path)
            if violation:
                # 保留原目标的扫掠保护。中转段必须通过原目标与中转点两项检查。
                if not via and violation.get("dip_mm") == 0 and self._can_return(cmd, s, start[s]):
                    alt, info = self._route(cmd, state, start, via=s)
                    if alt:
                        info["via_departure"] = s
                        return alt, info
                return [], dict(status="path_rejected", arm=s, executed=0, **violation)
        jaws = max(
            [0]
            + [
                math.ceil(abs(cmd[s + "_grip"] - self.grip[s]) / 0.18)
                for s in ARMS
                if s + "_grip" in cmd
            ]
        )
        total = max(cmd.get("hold", 1), n + jaws)
        actions = []
        for i in range(min(total, CAP)):
            act = {}
            for s in ARMS:
                act[s + "_arm_joint_state"] = (
                    arms[s][min(n - 1, i)] if s in arms else start[s]
                ).tolist()
                act[s + "_ee_joint_state"] = [
                    cmd.get(s + "_grip", self.grip[s]) if i >= n else self.grip[s]
                ]
            actions.append(act)
        return actions, dict(
            status="planned", planned=total, arm_steps=n, grip_steps=jaws, executed=0
        )

    def _turning_arms(self, cmd, state):
        """夹爪未全开，目标以原地转腕为主。只看指令，不猜物体是否在手中。"""
        for side in ARMS:
            if side in cmd and self.grip[side] < 0.999:
                mm, deg = error(shift(state[side + "_ee_pose"]), shift(cmd[side]))
                if mm <= POSITION_MM and deg > ANGLE_DEG:
                    yield side

    def _turn_drift(self, turning, step):
        # 与刚发出的路点比，避免把正常转腕路径中的弧线当成偏移。
        for side in turning:
            joints = step["action"][side + "_arm_joint_state"]
            planned = self.link(side, self.robots[side].ee_link_name, joints)
            measured = shift(step["pose"][side])[:3]
            drift = np.linalg.norm(jaw_center(planned) - measured)
            if drift > PAD_DEPTH / 2:
                return dict(arm=side, turn_error_mm=round(float(drift) * 1000, 3))

    def execute(self, cmd, state, log):
        from XPolicyLab.utils.action_chunks import validate_action_chunk

        actions, info = self.plan(cmd, state)
        if not actions:
            return info
        validate_action_chunk(actions, self.env)
        n = info["arm_steps"]
        turning = tuple(self._turning_arms(cmd, state))

        def errors():
            poses = self.feedback()
            return {s: error(shift(cmd[s]), shift(poses[s])) for s in ARMS if s in cmd}

        info["status"] = "complete" if len(actions) == info["planned"] else "partial"
        for i, a in enumerate(actions):
            if i == n and n and off_target(errors()):
                info["status"] = "jaw_deferred"
                break
            self.env.take_action(a)
            self.grip = {s: a[s + "_ee_joint_state"][0] for s in ARMS}
            info["executed"] += 1
            log.append(dict(action=a, pose=self.feedback(), fingers=self.fingers()))
            if self.env.is_episode_end():
                info["status"] = "closed"
                break
            if i < n and turning and (drift := self._turn_drift(turning, log[-1])):
                info.update(status="tracking_error", **drift)
                break
        info.update(
            error_mm_deg=errors(),
            grip_commands=self.grip.copy(),
            jaw_steps_done=max(0, info["executed"] - n),
        )
        if s := info.get("via_departure"):
            if info["status"] == "complete":
                delta = error(shift(self.departure[s][1]), shift(log[-1]["pose"][s]))
                info["status"] = "tracking_error" if off_target({s: delta}) else "partial"
            return info
        if info["status"] == "complete" and off_target(info["error_mm_deg"]):
            info["status"] = "tracking_error"
        elif info["status"] == "complete" and not info["grip_steps"]:
            for side in info["error_mm_deg"]:
                progress = low_progress(
                    shift(state[side + "_ee_pose"]), shift(cmd[side]), shift(log[-1]["pose"][side])
                )
                if progress:
                    info.update(status="low_progress", arm=side, **progress)
                    break
        self._remember_departure(cmd, info, log[-1])
        return info
