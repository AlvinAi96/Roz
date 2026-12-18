"""同步路点与像素测量。只使用相机、机器人本体和 URDF 参数。"""

import numpy as np

from scipy.spatial.transform import Rotation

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
    def __init__(self, arms, read):
        self.arms, self.read = arms, read

    def state(self):
        return {s: self.arms[s].fk(self.read(s)[:-1])[0].round(4).tolist() for s in SIDES}

    def tracking(self, command):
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
            stop |= err > 0.035 or angle > 20
        return report, stop

    def plan(self, targets):
        """仅用本体测量确定起点。全段预检，两臂都通过才提交。"""
        current = {s: self.read(s).copy() for s in SIDES}
        goals = {}
        n = 1
        for s in SIDES:
            target = targets[s]
            if not target:
                continue
            if len(target) not in (5, 6) or not np.isfinite(target).all():
                raise ValueError("每臂需要五个有限数，可附加倾角")
            x, y, z, yaw, grip = target[:5]
            tilt = target[5] if len(target) == 6 else None
            if not (-180 <= yaw <= 180 and 0 <= grip <= 1 and (tilt is None or 0 <= tilt <= 75)):
                raise ValueError("角度或夹爪开度超出范围")
            arm = self.arms[s]
            if not arm.in_workspace([x, y, z]):
                raise ValueError(s + " 目标超出工作区")
            start, rot = arm.fk(current[s][:-1])
            end = arm.solve(target[:4], current[s][:-1], tilt)
            _, goal_rot = arm.fk(end)
            # 以实测姿态为准。仅在接近方向和开合轴都连续时细分直线。
            angle = Rotation.from_matrix(rot.T @ goal_rot).magnitude()
            if angle < np.pi / 6:
                n = max(n, int(np.ceil(np.linalg.norm(target[:3] - start) / 0.025)))
            goals[s] = (start, np.asarray(target[:3]), goal_rot, grip, end)
        if not goals:
            raise ValueError("至少指定一只手")
        commands = []
        for i in range(1, n + 1):
            for s, (start, goal, rot, grip, end) in goals.items():
                q = current[s][:-1]
                if i == n and n == 1:
                    sol = end
                else:
                    sol = self.arms[s].inverse(start + (goal - start) * i / n, rot, q)
                if sol is None:
                    raise ValueError(f"{s} 中间路点 {i}/{n} 不可达")
                current[s][:-1] = sol
                current[s][-1] = grip
            cmd = np.concatenate([current[s] for s in SIDES])
            if not np.isfinite(cmd).all():
                raise ValueError("非有限关节目标")
            commands.append(cmd)
        return commands
