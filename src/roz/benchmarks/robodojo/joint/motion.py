"""X5 仿真。先为双臂规划，再验证和执行前缀。"""

import copy
import math
import numpy as np
from .base import vector
from roz.robots.x5 import shift

ARMS = ("left", "right")
CAP = 20
STEP = 0.05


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


def resample(paths):
    # 以累计最大轴变化参数化，保证每相邻目标之间的各轴变化有界。
    seq = {}
    for side, q in paths.items():
        dist = np.r_[0.0, np.cumsum(np.max(abs(np.diff(q, axis=0)), axis=1))]
        seq[side] = dist
    count = max([1] + [int(math.ceil(s[-1] / STEP)) for s in seq.values()])
    if count > 250:
        raise ValueError("path_too_long")
    result = {}
    for side, q in paths.items():
        s = seq[side]
        ticks = np.linspace(0, s[-1], count + 1)[1:]
        y = np.column_stack([np.interp(ticks, s, v) for v in q.T])
        if np.max(abs(np.diff(np.vstack([q[0], y]), axis=0))) > STEP + 1e-6:
            raise ValueError("jump")
        result[side] = y
    return count if paths else 0, result


class Motion:
    def __init__(self, env):
        self.env = env
        self.rm = env.robot_manager
        self.robots = {s: self.rm.get_robot_by_arm_name(s + "_arm") for s in ARMS}
        self.grip = None

    def feedback(self):
        from roz.functions.kinematics.hardware_fk import as_pose

        return {s: as_pose(self.link(s, r.ee_link_name)) for s, r in self.robots.items()}

    def link(self, side, name):
        from roz.functions.kinematics.hardware_fk import fk, from_pose

        r = self.robots[side]
        q = dict(zip(r.arm_joints_name, self.rm.get_joint(r)[0], strict=True))
        return from_pose(r.entity_origin_pose) @ fk(r.urdf_path, r.base_link, name, q)

    def fingers(self):
        return {
            s: np.asarray(self.rm.get_end_effector_real_val(r)[0]).tolist()
            for s, r in self.robots.items()
        }

    def plan(self, cmd, state):
        cmd = parse(cmd)
        if self.grip is None:
            self.grip = {s: float(np.clip(state[s + "_ee_joint_state"][0], 0, 1)) for s in ARMS}
        start = {s: np.array(self.rm.get_joint(r)[0], float) for s, r in self.robots.items()}
        paths = {}
        for s, r in self.robots.items():
            if s not in cmd:
                continue
            planner = self.rm.planner[r.robot_name]
            sol = planner.plan_path(
                start[s], cmd[s], real_robot_pose=copy.deepcopy(r.entity_origin_pose)
            )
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
            n, arms = resample(paths)
        except ValueError as e:
            return [], dict(status=str(e), executed=0)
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

    def execute(self, cmd, state, log):
        from XPolicyLab.utils.action_chunks import validate_action_chunk

        actions, info = self.plan(cmd, state)
        if not actions:
            return info
        validate_action_chunk(actions, self.env)
        n = info["arm_steps"]

        def errors():
            poses = self.feedback()
            return {s: error(shift(cmd[s]), shift(poses[s])) for s in ARMS if s in cmd}

        info["status"] = "complete" if len(actions) == info["planned"] else "partial"
        for i, a in enumerate(actions):
            if i == n and n and any(mm > 12 or deg > 6 for mm, deg in errors().values()):
                info["status"] = "jaw_deferred"
                break
            self.env.take_action(a)
            self.grip = {s: a[s + "_ee_joint_state"][0] for s in ARMS}
            info["executed"] += 1
            log.append(dict(action=a, pose=self.feedback(), fingers=self.fingers()))
            if self.env.is_episode_end():
                info["status"] = "closed"
                break
        info.update(
            error_mm_deg=errors(),
            grip_commands=self.grip.copy(),
            jaw_steps_done=max(0, info["executed"] - n),
        )
        return info
