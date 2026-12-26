"""持物是假设。仅以夹爪编码器和当前测得的可见表面建立随动包络，任务判定另行检查。"""


def held_profile(runtime, hardware, candidate_id):
    """优先复用可靠的圆柱拟合。其余形状用已核对的实测点云建立包络。"""
    measurements = runtime.measurements
    identity = next(
        (
            item
            for item in measurements.identities.values()
            if item["branch"] == runtime.branch
            and item["samples"].get(candidate_id) in {"after_lift", "while_held"}
        ),
        None,
    )
    try:
        profile = _measured_profile(runtime, hardware, candidate_id)
    except ValueError:
        cached = (identity or {}).get("held_profile")
        if cached is None or not _same_grasp_surface(runtime, cached, candidate_id):
            raise
        return {
            **cached,
            "candidate_id": candidate_id,
            "profile_reference_id": cached["candidate_id"],
        }
    if identity is not None:
        identity["held_profile"] = profile
    return profile


def _same_grasp_surface(runtime, prior, candidate_id):
    """保留同一次抓持已测出的轮廓，当前图须仍有同物体的独立实测支持。"""
    from roz.functions.evidence.evidence import sample
    from roz.tools.perception.common.target_identity import shared_held_surface

    try:
        old = sample(runtime, prior["candidate_id"], require_unique=False)
        live = sample(runtime, candidate_id, require_unique=False)
        return (
            abs(live["opening"] - prior["opening_m"]) <= 0.003
            and shared_held_surface(runtime, old, live) >= 0.50
        )
    except (KeyError, OSError, ValueError):
        return False


def _measured_profile(runtime, hardware, candidate_id):
    try:
        return _cylinder_profile(runtime, hardware, candidate_id)
    except ValueError as cylinder_error:
        from roz.functions.geometry.surface_payload import surface_payload_profile

        try:
            return surface_payload_profile(runtime, hardware, candidate_id)
        except ValueError as surface_error:
            raise ValueError(
                f"{surface_error}；圆柱模型也不适用（{cylinder_error}）"
            ) from surface_error


def attach_payload(model, profile, opening, runtime=None, *, history=None):
    """规划和执行刷新共用同一模型选择。旧版封存的圆柱描述继续有效。"""
    if profile.get("geometry") == "surface_envelope":
        from roz.functions.geometry.surface_payload import HeldSurface

        return HeldSurface(model, profile, opening, runtime, history=history)
    return HeldCylinder(model, profile, opening)


def _cylinder_profile(runtime, hardware, candidate_id):
    """检查闭合后的目标是否在指间。测得的开度和表面必须同时支持圆柱假设。"""
    import numpy as np

    from roz.tools.action.single.gripper import width
    from roz.tools.perception.common.measurement import read_points
    from roz.tools.verification.single.payload_evidence import rim_evidence

    item = runtime.measurements.for_planning(candidate_id)
    observation = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    opening = width(observation)
    if opening is None or not 0.012 < opening < 0.075:
        raise ValueError("开度不足以支持持物假设")
    p, R, _ = hardware.evaluate(hardware.current_q)
    if R[2, 2] > -0.99:
        raise ValueError("当前仅支持直立夹持")
    world = (
        read_points(runtime, item) @ hardware.data.xmat[1].reshape(3, 3).T + hardware.data.xpos[1]
    )
    local = (world - p) @ R
    radial = np.linalg.norm(local[:, :2], axis=1)
    near = (np.abs(radial - opening / 2) < 0.006) & (local[:, 2] > -0.03) & (local[:, 2] < 0.15)
    if near.sum() < 32 or near.mean() < 0.4:
        raise ValueError("候选可见表面与指间范围不一致")
    top, bottom = np.quantile(local[near, 2], [0.02, 0.98])
    if top > 0.01 or bottom < 0.025:
        raise ValueError("可见高度不足，无法验证指间目标")
    profile = dict(
        geometry="cylinder",
        candidate_id=candidate_id,
        opening_m=opening,
        top_m=float(top),
        bottom_m=float(bottom),
        radius_m=float(np.quantile(radial[near], 0.995)),
        surface_points=int(near.sum()),
        scope="以当前夹持圆柱随末端移动为假设，遮挡部分未知",
    )
    witness = rim_evidence(runtime, item, profile)
    if witness is not None:
        profile["rim_evidence"] = witness
    return profile


def confirm_edge(points, cameras, inside, boundary):
    """用另一台相机的密集采样核对轮廓。只匹配最初的点，禁止逐点向外扩张。"""
    import numpy as np
    from scipy.spatial import cKDTree

    confirmed = np.zeros(len(points), dtype=bool)
    # 同一机位重复拍摄不能充当独立视角。每次只使用一帧作为佐证。
    for camera, section in cameras:
        if not camera:
            continue
        ids = np.flatnonzero(boundary[section]) + section.start
        if not len(ids):
            continue
        for other, view in cameras:
            if not other or other == camera:
                continue
            witnesses = points[view][inside[view]]
            if len(witnesses) < 3:
                continue
            # 取跨视角标定验收上限的一半。单个近邻无法证明是连续表面。
            distances, _ = cKDTree(witnesses).query(points[ids], k=3)
            confirmed[ids] |= distances[:, 2] <= 0.0015
    return confirmed


class HeldCylinder:
    """把当前指间表面与静态障碍分开。每次更新视角时复核夹爪和点云。"""

    def __init__(self, model, profile, opening):
        import numpy as np
        from scipy.spatial import cKDTree

        if opening is None or abs(opening - profile["opening_m"]) > 0.006:
            raise ValueError("抓持开度发生变化，请停止并重新观测")
        if not model.support:
            raise ValueError("缺少支撑面证据")
        p, R, _ = model.hardware.evaluate(model.current_q)
        self.profile = profile
        self.world = model.world
        self.radius = profile["radius_m"]
        self.top = profile["top_m"]
        self.bottom = profile["bottom_m"]
        self.level = model.support["height_m"]
        points = self.world.points
        local = (points - p) @ R
        radius = np.linalg.norm(local[:, :2], axis=1)
        self.carried = (
            (radius <= opening / 2 + 0.006)
            & (local[:, 2] >= self.top - 0.004)
            & (local[:, 2] <= self.bottom + 0.004)
            & (points[:, 2] > self.level + 0.003)
        )
        if (self.carried & (np.abs(radius - opening / 2) < 0.006)).sum() < 16:
            raise ValueError("没有足够的指间表面支持持物假设")
        boundary = (
            (radius > opening / 2 + 0.006)
            & (radius <= opening / 2 + 0.0075)
            & (np.abs(local[:, 2] - self.top) <= 0.004)
            & (points[:, 2] > self.level + 0.003)
        )
        self.confirmed = confirm_edge(
            points,
            getattr(getattr(model, "scene", None), "camera_slices", ()),
            self.carried,
            boundary,
        )
        if witness := profile.get("rim_evidence"):
            ids = np.flatnonzero(boundary)
            # 这是抬升前的指间局部观测。当前位置仍须有两点近邻才能归属。
            distances, _ = cKDTree(witness["points_gripper_m"]).query(local[ids], k=2)
            self.confirmed[ids] |= distances[:, 1] <= 0.0025
        self.carried |= self.confirmed
        # 被确认的突出部分也要随手移动，并计入后续避障半径。
        self.radius = max(self.radius, float(radius[self.confirmed].max(initial=0)))
        # 桌面保留为独立约束。起点可从支撑面抬离，但不能进一步压入桌面。
        self.floor = min(self.level + 0.002, p[2] - self.bottom)
        static = (~self.carried) & (points[:, 2] > self.level + 0.003)
        self.points = points[static]
        self.margin = self.world.uncertainty[static]
        self.tree = cKDTree(self.points)
        self.range = (
            self.radius + max(abs(self.top), abs(self.bottom)) + float(self.margin.max(initial=0))
        )
        self.indices = np.flatnonzero(self.carried)
        self.local = local[self.indices]
        self.world.held = self

    def transformed(self):
        """按当前待检位姿刚性搬运指间表面。桌面和其余场景点保持不动。"""
        h = self.world.hardware
        p = h.data.site_xpos[h.site]
        R = h.data.site_xmat[h.site].reshape(3, 3)
        return self.local @ R.T + p

    def collisions(self):
        """对每个位姿检查倾斜、桌面与圆柱内外的其他已测障碍。"""
        import numpy as np

        h = self.world.hardware
        p = h.data.site_xpos[h.site]
        R = h.data.site_xmat[h.site].reshape(3, 3)
        if R[2, 2] > -0.98:
            return [dict(source="持物姿态偏离竖直方向")]
        base = p[2] + R[2, 2] * self.bottom - self.radius * np.linalg.norm(R[2, :2])
        if base < self.floor - 0.001:
            return [dict(source="随动包络与支撑面相交", minimum_z_m=float(base))]
        ids = self.tree.query_ball_point(p, self.range)
        if ids:
            local = (self.points[ids] - p) @ R
            d = np.linalg.norm(local[:, :2], axis=1) - self.radius
            gap = np.maximum(self.top - local[:, 2], local[:, 2] - self.bottom)
            hits = np.flatnonzero((d < self.margin[ids]) & (gap < self.margin[ids]))
            if len(hits):
                return [
                    dict(
                        source="随动包络与已测障碍相交",
                        point_world=self.points[ids[hits[0]]].tolist(),
                    )
                ]
        return []
