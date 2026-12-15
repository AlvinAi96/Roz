"""将核对过的物体表面转换成随夹爪变换的三维包络。"""

import itertools


def surface_payload_profile(runtime, hardware, candidate_id):
    """只有当前分支的持物证据通过，才从当前分割及夹爪开度生成包络。"""
    import numpy as np

    from roz.tools.gripper import width
    from roz.tools.measurement import read_points
    from roz.tools.target_identity import current_held_evidence, maximum_gripper_opening

    item = runtime.measurements.for_planning(candidate_id)
    evidence = current_held_evidence(runtime, candidate_id)
    observation = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    opening = width(observation)
    maximum = maximum_gripper_opening(runtime)
    if opening is None or maximum is None or opening >= maximum - 0.005:
        raise ValueError("没有观察到夹爪闭合")
    p, rotation, _ = hardware.evaluate(hardware.current_q)
    base = hardware.data.xmat[1].reshape(3, 3)
    points = (read_points(runtime, item) @ base.T + hardware.data.xpos[1] - p) @ rotation
    near = (np.abs(points[:, 0]) <= opening / 2 + 0.01) & (np.linalg.norm(points[:, 1:], axis=1) < 0.055)
    if near.sum() < 18 or len(points) < 64:
        raise ValueError("实测持物表面未充分覆盖夹爪指间")
    lo, hi = np.quantile(points, [0.004, 0.996], axis=0)
    if np.ptp(points, axis=0).max() > 0.35 or (hi - lo < 0.006).any():
        raise ValueError("无法约束物体的三维包络，请补取其他角度")
    # 稠密表面按空间格采样。包络单独保留完整边界，不受采样点数量影响。
    _, retained = np.unique(np.floor(points / 0.0025), axis=0, return_index=True)
    return {"geometry": "surface_envelope", "candidate_id": candidate_id, "opening_m": opening,
            "surface_points": int(len(points)), "points_gripper_m": points[retained].tolist(),
            "min_gripper_m": (lo - 0.004).tolist(), "max_gripper_m": (hi + 0.004).tolist(),
            "target_evidence_event": evidence,
            "scope": "根据当前可见形状给出的随动包络，遮挡下真实几何未知"}


class HeldSurface:
    def __init__(self, model, profile, opening):
        import numpy as np
        from scipy.spatial import cKDTree

        if opening is None or abs(opening - profile["opening_m"]) > 0.006:
            raise ValueError("抓持开度发生变化，请停止并重新观测")
        if not model.support:
            raise ValueError("缺少支撑面证据")
        self.world = model.world
        self.lower, self.upper = map(np.asarray, (profile["min_gripper_m"], profile["max_gripper_m"]))
        self.corners = np.array(list(itertools.product(*zip(self.lower, self.upper))))
        self.floor = model.support["height_m"]
        p, rotation, _ = model.hardware.evaluate(model.current_q)
        local = (self.world.points - p) @ rotation
        above = self.world.points[:, 2] > self.floor + 0.003
        distances, _ = cKDTree(profile["points_gripper_m"]).query(local, k=2)
        carried = above & (distances[:, 0] <= 0.0025) & (distances[:, 1] <= 0.0045)
        if carried.sum() < 16:
            raise ValueError("新视角无法复核可见表面仍随夹爪运动")
        self.carried = carried
        self.indices = np.flatnonzero(carried)
        self.local = local[self.indices]
        static = above & ~carried
        self.points = self.world.points[static]
        self.margin = self.world.uncertainty[static]
        self.tree = cKDTree(self.points)
        self.radius = float(np.linalg.norm(self.corners, axis=1).max() + self.margin.max(initial=0))
        self.world.held = self

    def _pose(self):
        hardware = self.world.hardware
        return hardware.data.site_xpos[hardware.site], hardware.data.site_xmat[hardware.site].reshape(3, 3)

    def transformed(self):
        p, rotation = self._pose()
        return self.local @ rotation.T + p

    def collisions(self):
        import numpy as np

        p, rotation = self._pose()
        minimum = float((self.corners @ rotation.T + p)[:, 2].min())
        if minimum < self.floor - 0.001:
            return [{"source": "随动包络与实测支撑面相交", "minimum_z_m": minimum}]
        ids = self.tree.query_ball_point(p, self.radius)
        if ids:
            relative = (self.points[ids] - p) @ rotation
            gaps = np.maximum(self.lower - relative, relative - self.upper)
            hits = np.flatnonzero((gaps <= self.margin[ids, None]).all(axis=1))
            if len(hits):
                return [{"source": "随动包络与实测障碍相交",
                         "point_world": self.points[ids[hits[0]]].tolist()}]
        return []
