"""将核对过的物体表面转换成随夹爪变换的三维包络。"""

import itertools


def near_fingers(points, opening):
    """筛出夹爪坐标系中接近指间的可见表面。"""
    import numpy as np

    return (np.abs(points[:, 0]) <= opening / 2 + 0.01) & (
        np.linalg.norm(points[:, 1:], axis=1) < 0.055
    )


def surface_payload_profile(
    runtime,
    hardware,
    candidate_id,
    *,
    trial_evidence=None,
    pre_contact_id=None,
    earlier_view_id=None,
):
    """用当前持物证据生成包络，或由内部闭环为竖直试抬建立临时假设。"""
    import numpy as np

    from roz.tools.action.single.gripper import width
    from roz.tools.perception.common.measurement import read_points
    from roz.tools.perception.common.target_identity import (
        current_held_evidence,
        maximum_gripper_opening,
    )

    item = runtime.measurements.for_planning(candidate_id)
    evidence = (
        current_held_evidence(runtime, candidate_id) if trial_evidence is None else trial_evidence
    )
    observation = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
    opening = width(observation)
    maximum = maximum_gripper_opening(runtime)
    if opening is None or maximum is None or opening >= maximum - 0.005:
        raise ValueError("没有观察到夹爪闭合")
    p, rotation, _ = hardware.evaluate(hardware.current_q)
    base = hardware.data.xmat[1].reshape(3, 3)
    surface = read_points(runtime, item)
    observed_captures = [item["obs_id"]]
    supporting_event = None
    supporting = runtime.measurements.supporting_views.get(candidate_id)
    if supporting is not None:
        additional = runtime.measurements.for_planning(supporting[0])
        surface = np.vstack((surface, read_points(runtime, additional)))
        observed_captures.append(additional["obs_id"])
        supporting_event = supporting[1]
    observed_count = len(surface)
    pre_contact_reference = pre_contact_id if trial_evidence is not None else None
    pre_contact_supporting_id = None
    if trial_evidence is not None and pre_contact_id is not None:
        from scipy.spatial import cKDTree

        pre_contact = runtime.measurements.candidates[pre_contact_id]
        earlier = read_points(runtime, pre_contact)
        # 夹爪闭合后可能遮住一部分表面。仅当未遮住的重叠面仍支持原位置，
        # 才把同一个已验证实体的接触前表面用于试抬包络。
        forward = (cKDTree(surface).query(earlier)[0] <= 0.004).mean()
        reverse = (cKDTree(earlier).query(surface)[0] <= 0.004).mean()
        if min(forward, reverse) >= 0.45:
            old_support = runtime.measurements.supporting_views.get(pre_contact_id)
            if old_support is None and earlier_view_id is not None:
                old_support = runtime.measurements.supporting_views.get(earlier_view_id)
            if old_support is not None:
                old_side = runtime.measurements.candidates[old_support[0]]
                # 下降前的腕部相机还看得到夹指之后会遮住的侧面。
                # 仅在原选实体和闭爪后的共同表面都支持重叠时保留它。
                secondary = read_points(runtime, old_side)
                near_current = cKDTree(surface).query(secondary)[0]
                near_earlier = cKDTree(earlier).query(secondary)[0]
                consistent = (near_current <= 0.006) & (near_earlier <= 0.006)
                if consistent.mean() >= 0.45:
                    earlier = np.vstack((earlier, secondary[consistent]))
                    pre_contact_supporting_id = old_side["candidate_id"]
            surface = np.vstack((surface, earlier))
        else:
            pre_contact_id = None
    points = (surface @ base.T + hardware.data.xpos[1] - p) @ rotation
    near = near_fingers(points, opening)
    if near.sum() < 18 or len(points) < 64:
        raise ValueError("实测持物表面未充分覆盖夹爪指间")
    from_current = np.arange(len(points)) < observed_count
    if trial_evidence is None or supporting_event is not None:
        component = connected_surface_mask(points, near)
        points, from_current = points[component], from_current[component]
    if np.ptp(points, axis=0).max() > 0.35:
        raise ValueError("无法约束物体的三维包络，请补取其他角度")
    lo, hi = np.quantile(points, [0.004, 0.996], axis=0)
    if (hi - lo < 0.006).any():
        raise ValueError("无法约束物体的三维包络，请补取其他角度")
    # 稠密表面按空间格采样。包络单独保留完整边界，不受采样点数量影响。
    spacing = 0.001 if supporting_event is not None else 0.0025
    while True:
        _, retained = np.unique(np.floor(points / spacing), axis=0, return_index=True)
        if len(retained) <= 16000:
            break
        spacing *= 1.25
    profile = {
        "geometry": "surface_envelope",
        "candidate_id": candidate_id,
        "opening_m": opening,
        "surface_points": int(len(points)),
        "points_gripper_m": points[retained].tolist(),
        "min_gripper_m": (lo - 0.004).tolist(),
        "max_gripper_m": (hi + 0.004).tolist(),
        "target_evidence_event": evidence,
        "supporting_view_event": supporting_event,
        "observed_capture_ids": observed_captures,
        "pre_contact_candidate_id": pre_contact_id,
        "pre_contact_supporting_id": pre_contact_supporting_id,
        "surface_sampling_m": spacing,
        "trial_lift": trial_evidence is not None,
        "scope": "根据当前可见形状给出的随动包络，遮挡下真实几何未知",
    }
    if trial_evidence is not None and pre_contact_id is not None:
        profile["observed_sample_indices"] = np.flatnonzero(from_current[retained]).tolist()
    if supporting_event is not None:
        from scipy.spatial import ConvexHull, QhullError

        try:
            # 深度掩码边缘可能有少量相连的异常射线。保留实测主体，
            # 稳健边界之外仍以当前障碍模型检查。
            trimmed = points[((points >= lo - 0.003) & (points <= hi + 0.003)).all(axis=1)]
            hull = ConvexHull(trimmed)
        except QhullError:
            pass
        else:
            # 双视角证据足够时，用膨胀凸包覆盖实测形状及其内部空间。
            # 单视角或退化数据保留原包围盒。
            profile["convex_hull"] = {
                "vertices": trimmed[hull.vertices].tolist(),
                "planes": hull.equations.tolist(),
                "margin_m": 0.006,
            }
    if trial_evidence is not None:
        profile["trial_origin"] = {"position": p.tolist(), "rotation": rotation.tolist()}
        profile["pre_contact_reference"] = pre_contact_reference
    elif candidate_id in runtime.measurements.verified_lifts:
        profile["lift_evidence"] = runtime.measurements.verified_lifts[candidate_id]
    return profile


def connected_surface(points, near):
    """抬起后保留与指间相连的实测表面，把分割中的脱离深度留给静态障碍物。"""
    return points[connected_surface_mask(points, near)]


def connected_surface_mask(points, near):
    """保留原像素点顺序，供试抬融合继续标记真实当前深度。"""
    import numpy as np
    from scipy.ndimage import label

    cells = np.floor((points - points.min(axis=0)) / 0.005).astype(int)
    dimensions = cells.max(axis=0) + 1
    if np.prod(dimensions, dtype=float) > 2_000_000:
        raise ValueError("分割覆盖范围过大，无法核对夹爪附近的连通表面")
    grid = np.zeros(tuple(dimensions), dtype=bool)
    grid[tuple(cells.T)] = True
    labels, _ = label(grid, structure=np.ones((3, 3, 3), dtype=bool))
    membership = labels[tuple(cells.T)]
    counts = np.bincount(membership[near])
    component = counts.argmax()
    kept = membership == component
    if counts[component] < 0.65 * near.sum() or kept.sum() < max(64, 0.55 * len(points)):
        raise ValueError("无法从闭爪后的分割分离与指间连通的主要物体表面")
    return kept


class HeldSurface:
    def __init__(self, model, profile, opening, runtime=None, *, history=None):
        import numpy as np
        from scipy.spatial import cKDTree

        if opening is None or abs(opening - profile["opening_m"]) > 0.006:
            raise ValueError("抓持开度发生变化，请停止并重新观测")
        if not model.support:
            raise ValueError("缺少支撑面证据")
        self.world = model.world
        self.lower, self.upper = map(
            np.asarray, (profile["min_gripper_m"], profile["max_gripper_m"])
        )
        self.corners = np.array(list(itertools.product(*zip(self.lower, self.upper))))
        hull = profile.get("convex_hull")
        self.planes = None if hull is None else np.asarray(hull["planes"])
        self.clearance = None
        self.trial_origin = profile.get("trial_origin")
        self.trial_retreat = profile.get("trial_retreat", False)
        self.padding = 0.0 if hull is None else hull["margin_m"]
        if hull is not None:
            self.corners = np.asarray(hull["vertices"])
            self.lower = self.corners.min(axis=0) - self.padding
            self.upper = self.corners.max(axis=0) + self.padding
        self.floor = model.support["height_m"]
        p, rotation, _ = model.hardware.evaluate(model.current_q)
        self.minimum_height = self.floor - 0.001
        if profile.get("trial_lift"):
            # 试抬起点可以接触原支撑面。只补偿可见包络的膨胀量。
            start_p = np.asarray(self.trial_origin["position"]) if self.trial_origin else p
            start_r = np.asarray(self.trial_origin["rotation"]) if self.trial_origin else rotation
            bottom = float((self.corners @ start_r.T + start_p)[:, 2].min()) - self.padding
            self.minimum_height = min(self.minimum_height, max(bottom - 0.001, self.floor - 0.008))
        local = (self.world.points - p) @ rotation
        above = self.world.points[:, 2] > self.floor + 0.003
        samples = np.asarray(profile["points_gripper_m"])
        # 第一近邻须在本次检查的最大允许距离内。远处点仍参与碰撞。
        proximity = 0.006 if profile.get("pre_contact_reference") else 0.0035
        box = (
            (local >= samples.min(axis=0) - proximity) & (local <= samples.max(axis=0) + proximity)
        ).all(axis=1)
        indices = np.flatnonzero(above & box)
        distances, neighbors = cKDTree(samples).query(local[indices], k=2)
        carried = np.zeros(len(local), dtype=bool)
        carried[indices] = (distances[:, 0] <= 0.0025) & (distances[:, 1] <= 0.0045)
        scene = getattr(model, "scene", None)
        view_ids = {view[4] for view in getattr(scene, "views", ())}
        if view_ids.intersection(profile.get("observed_capture_ids", ())):
            # 当前点云中直接来自选定掩码的实测点可能只占一个采样格。
            # 同帧的精确重合足以确认该点归属。后续帧仍需要局部双点支持。
            exact = distances[:, 0] <= 0.000001
            if "observed_sample_indices" in profile:
                exact &= np.isin(neighbors[:, 0], profile["observed_sample_indices"])
            carried[indices] |= exact
        if runtime is not None and profile.get("lift_evidence"):
            from roz.tools.verification.single.payload_evidence import original_mask_matches

            fringe = indices[
                ~carried[indices] & (distances[:, 0] <= 0.0035) & (distances[:, 1] <= 0.0045)
            ]
            if len(fringe):
                carried[fringe] |= original_mask_matches(
                    runtime, profile, model, self.world.points[fringe]
                )
        if (
            runtime is not None
            and profile.get("trial_lift")
            and profile.get("pre_contact_candidate_id")
        ):
            from roz.tools.verification.single.payload_evidence import trial_closing_surface

            fringe = indices[~carried[indices] & (distances[:, 1] <= 0.0045)]
            if len(fringe):
                carried[fringe] |= trial_closing_surface(
                    runtime,
                    profile,
                    model,
                    self.world.points[fringe],
                    p,
                )
        if runtime is not None and profile.get("pre_contact_supporting_id"):
            from roz.tools.verification.single.payload_evidence import trial_mask_matches

            fringe = indices[~carried[indices] & (distances[:, 1] <= 0.0045)]
            if len(fringe):
                carried[fringe] |= trial_mask_matches(
                    runtime, profile, model, self.world.points[fringe]
                )
        if runtime is not None and profile.get("trial_motion_evidence"):
            from roz.tools.verification.single.payload_evidence import moved_trial_surface

            pending = np.zeros(len(local), dtype=bool)
            pending[indices] = distances[:, 1] <= 0.006
            carried |= moved_trial_surface(
                runtime,
                profile["trial_motion_evidence"],
                self.world,
                local,
                pending & ~carried,
                scene,
            )
        observed = set(profile.get("observed_capture_ids", ()))
        dual_view = (
            len(observed) >= 2 and observed <= view_ids and profile.get("supporting_view_event")
        )
        prior_id = profile.get("pre_contact_reference")
        if (
            runtime is not None
            and prior_id
            and self.trial_origin
            and dual_view
            and self.planes is not None
        ):
            reference = runtime.measurements.candidates[prior_id]
            frame = runtime.sensing.captures.get(reference["obs_id"])
            if (
                frame is not None
                and frame["depth"] is not None
                and frame["metadata"]["branch"] == runtime.branch
            ):
                from roz.tools.perception.common.measurement import read_mask
                from roz.tools.verification.single.payload_evidence import prior_surface_evidence

                edge = indices[~carried[indices] & (distances[:, 1] <= 0.006)]
                signed = np.einsum("ij,kj->ik", local[edge], self.planes[:, :3])
                edge = edge[(signed + self.planes[:, 3] <= self.padding).all(axis=1)]
                if len(edge):
                    # 边缘须处在包络内，且接触前此处是净空或已选目标的连续表面。
                    confirmed = prior_surface_evidence(
                        self.world.points[edge],
                        frame,
                        np.maximum(0.012, self.world.uncertainty[edge]),
                        read_mask(runtime, reference),
                    )
                    carried[edge[confirmed]] = True
        lift = profile.get("lift_evidence")
        if runtime is not None and lift is not None:
            from roz.tools.verification.single.payload_evidence import lift_surface_matches

            nearby = ((local >= self.lower - 0.012) & (local <= self.upper + 0.012)).all(axis=1)
            # 双视角均为当前帧时，把反投影像素与体素抽样误差纳入近邻检查。
            # 最终仍由抬升前的静态观测排除原先存在的固定障碍。
            current_support = None
            if dual_view:
                depth_error = self.world.uncertainty[indices]
                tolerance = np.clip(depth_error / 2, 0.0025, 0.0035)
                current_support = np.zeros(len(local), dtype=bool)
                current_support[indices] = (distances[:, 0] <= tolerance) & (
                    distances[:, 1] <= tolerance
                )
                if self.planes is not None:
                    # 第二近邻可受整份测距误差影响，仍须核对第一近邻与实测包络。
                    edge = (distances[:, 0] <= tolerance) & (distances[:, 1] <= depth_error)
                    fringe = indices[edge & ~current_support[indices] & ~carried[indices]]
                    signed = np.einsum("ij,kj->ik", local[fringe], self.planes[:, :3])
                    current_support[fringe] = (signed + self.planes[:, 3] <= self.padding).all(
                        axis=1
                    )
            if history is not None:
                motion_support = history.corroborate(lift, self.world, local, above & nearby, p)
                current_support = (
                    motion_support if current_support is None else current_support | motion_support
                )
            carried |= lift_surface_matches(
                runtime,
                lift,
                self.world,
                local,
                above & ~carried & nearby,
                current_support,
            )
        if carried.sum() < 16:
            raise ValueError("新视角无法复核可见表面仍随夹爪运动")
        self.carried = carried
        self.indices = np.flatnonzero(carried)
        self.local = local[self.indices]
        static = above & ~carried
        self.points = self.world.points[static]
        self.margin = self.world.uncertainty[static]
        self.tree = cKDTree(self.points)
        self.radius = float(
            np.linalg.norm(self.corners, axis=1).max() + self.margin.max(initial=0) + self.padding
        )
        self.world.held = self

    def _pose(self):
        hardware = self.world.hardware
        return hardware.data.site_xpos[hardware.site], hardware.data.site_xmat[
            hardware.site
        ].reshape(3, 3)

    def transformed(self):
        p, rotation = self._pose()
        return self.local @ rotation.T + p

    def contact_candidates(self, position, rotation):
        """在测量误差范围内先筛选与随动包围盒相交的静态点。"""
        import numpy as np

        ids = np.asarray(self.tree.query_ball_point(position, self.radius), dtype=int)
        relative = (self.points[ids] - position) @ rotation
        gaps = np.maximum(self.lower - relative, relative - self.upper)
        near = (gaps <= self.margin[ids, None]).all(axis=1)
        return ids[near], relative[near]

    def collisions(self):
        import numpy as np

        p, rotation = self._pose()
        minimum = float((self.corners @ rotation.T + p)[:, 2].min()) - self.padding
        if minimum < self.minimum_height:
            return [{"source": "随动包络与实测支撑面相交", "minimum_z_m": minimum}]
        ids, relative = self.contact_candidates(p, rotation)
        if self.planes is not None and len(ids):
            signed = np.einsum("ij,kj->ik", relative, self.planes[:, :3]) + self.planes[:, 3]
            near = (signed - self.padding <= self.margin[ids, None]).all(axis=1)
            if self.trial_origin and not self.trial_retreat:
                near &= ~self.separating(p, rotation, ids, signed)
            if self.clearance is not None:
                from roz.tools.planning.single.payload_clearance import separating_points

                near &= ~separating_points(self, self.clearance, p, rotation, ids, signed)
            ids = ids[near]
        if len(ids):
            return [
                {"source": "随动包络与实测障碍相交", "point_world": self.points[ids[0]].tolist()}
            ]
        return []

    def separating(self, p, rotation, ids, signed):
        """试抬时只允许向上离开原本在实测凸包外的近邻，始终以原始起点为参照。"""
        import numpy as np

        origin = np.asarray(self.trial_origin["position"])
        axes = np.asarray(self.trial_origin["rotation"])
        delta = p - origin
        if (
            delta[2] < -0.001
            or np.linalg.norm(delta[:2]) > 0.005
            or (3 - np.trace(axes.T @ rotation)) > 0.0025
        ):
            return np.zeros(len(ids), dtype=bool)
        normals = self.planes[:, :3]
        before = (self.points[ids] - origin) @ axes
        before = before @ normals.T + self.planes[:, 3]
        downward = normals @ axes[2] <= -0.25
        return ((before >= 0.001) & downward & (signed >= before - 0.0005)).any(axis=1)
