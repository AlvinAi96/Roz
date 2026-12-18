"""同步路点与像素测量。只使用相机、机器人本体和 URDF 参数。"""

import numpy as np

from .kinematics import Arm

SIDES = ("left", "right")


def measure(camera, points):
    """按相机内外参把可见表面深度还原到世界坐标。"""
    depth = camera["depth"].squeeze()
    ext = camera["extrinsic_cv"]
    result = []
    for u, v in points:
        if not (0 <= v < depth.shape[0] and 0 <= u < depth.shape[1]):
            raise ValueError("像素超出画面")
        z = float(depth[v, u]) / 1000
        if not np.isfinite(z) or z <= 0:
            result.append(None)
            continue
        xyz = np.linalg.solve(camera["intrinsic_cv"], [u, v, 1]) * z
        result.append((ext[:3, :3].T @ (xyz - ext[:3, 3])).round(4).tolist())
    return result


class Control:
    def __init__(self, env):
        self.env = env
        self.arms = {side: Arm(env.robot, side) for side in SIDES}

    def state(self):
        return {
            s: np.round(getattr(self.env.robot, f"get_{s}_tcp_pose")()[:3], 4).tolist()
            for s in SIDES
        }

    def plan(self, targets):
        """先同时校验两臂，任一目标不可达时不执行。空列表表示原地保持。"""
        current = {s: np.array(getattr(self.env.robot, f"get_{s}_arm_jointState")()) for s in SIDES}
        goals = {}
        for s in SIDES:
            target = targets[s]
            if not target:
                continue
            if len(target) != 5 or not np.isfinite(target).all():
                raise ValueError("每臂需要五个有限数")
            x, y, z, yaw, grip = target
            if not (
                -0.55 <= x <= 0.55
                and -0.5 <= y <= 0.4
                and 0.74 <= z <= 1.2
                and -180 <= yaw <= 180
                and 0 <= grip <= 1
            ):
                raise ValueError("目标超出工作区")
            goals[s] = np.array(target, dtype=float)
        if not goals:
            raise ValueError("至少指定一只手")
        start = self.state()
        # 在已竖直的接近段细分笛卡尔路点，减少关节空间弧线带来的侧偏。
        n = 1
        for s in goals:
            axis = self.arms[s].fk(current[s][:6])[1][:, 0]
            if axis[2] < -0.98:
                n = max(n, int(np.ceil(np.linalg.norm(goals[s][:3] - start[s]) / 0.025)))
        commands = []
        for i in range(1, n + 1):
            for s, target in goals.items():
                pt = target[:4].copy()
                pt[:3] = start[s] + (target[:3] - start[s]) * i / n
                current[s][:6] = self.arms[s].solve(pt, current[s][:6])
                current[s][6] = target[4]
            cmd = np.concatenate([current[s] for s in SIDES])
            if not np.isfinite(cmd).all() or np.max(np.abs(cmd)) > 10:
                raise ValueError("关节目标溢出")
            commands.append(cmd)
        return commands
