"""由实测表面拟合支撑区和容器开口，供候选生成和落点核对共用。"""


def placement_region(points, relation):
    """拟合水平支撑面或大致水平的连续闭合口沿。覆盖有缺口则保留未知。"""
    try:
        return _polygon_region(points, relation)
    except ValueError as polygon_error:
        if relation != "inside":
            raise
        try:
            return _rectangular_opening(points)
        except ValueError:
            raise polygon_error from None


def _polygon_region(points, relation):
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    points = np.asarray(points, dtype=float)
    if (
        len(points) < 48
        or points.ndim != 2
        or points.shape[1] != 3
        or not np.isfinite(points).all()
    ):
        raise ValueError("目的地可见表面不足")
    if relation == "inside":
        height = float(np.quantile(points[:, 2], 0.95))
        surface = points[np.abs(points[:, 2] - height) <= 0.007]
    elif relation == "on":
        # 取占据面积最多的近水平深度带，避免把高但细的边缘当作整个承托面。
        z = points[:, 2]
        levels = np.arange(float(z.min()), float(z.max()) + 0.004, 0.004)
        occupied = []
        for level in levels:
            band = points[np.abs(z - level) <= 0.004]
            cells = np.unique(np.floor(band[:, :2] / 0.004), axis=0)
            occupied.append((len(cells), float(level), band))
        _, height, surface = max(occupied, key=lambda band: (band[0], band[1]))
        if len(surface):
            height = float(np.median(surface[:, 2]))
    else:
        raise ValueError("放置关系须为 on 或 inside")
    if len(surface) < 32:
        raise ValueError("同一高度的可见表面不足")
    xy = surface[:, :2]
    try:
        hull = ConvexHull(xy)
    except QhullError as exc:
        raise ValueError("可见区域只覆盖狭窄边缘") from exc
    polygon = xy[hull.vertices]
    center = polygon.mean(axis=0)
    if hull.volume < 0.00035 or np.ptp(polygon, axis=0).min() < 0.02:
        raise ValueError("目的地区域的跨度不足")
    if relation == "inside":
        angles = np.sort(np.arctan2(*(xy - center).T[::-1]))
        largest_gap = float(np.diff(np.r_[angles, angles[0] + 2 * np.pi]).max())
        edges = np.roll(polygon, -1, axis=0) - polygon
        if largest_gap > np.pi / 4 or np.linalg.norm(edges, axis=1).max() > 0.045:
            raise ValueError("口沿未形成足够连续的可见闭合边界")
        # 必须看见口沿下方、位于开口投影内的表面，排除实心平顶。
        horizontal = points[:, :2] @ hull.equations[:, :2].T + hull.equations[:, 2]
        if ((horizontal.max(axis=1) < -0.008) & (points[:, 2] < height - 0.012)).sum() < 12:
            raise ValueError("缺少开口内的低处表面证据")
    return {
        "relation": relation,
        "model": "visible_polygon",
        "height_m": height,
        "center_xy_m": center.tolist(),
        "polygon_xy_m": polygon.tolist(),
        "edges": hull.equations.tolist(),
        "support_points": surface,
        "margin_m": 0.006,
    }


def _rectangular_opening(points):
    """四条直边可独立估计开口，无需把圆弧的连续取样条件套到矩形上。"""
    import numpy as np
    from scipy.spatial import ConvexHull

    from roz.tools.perception.common.basket import fit_opening

    opening = fit_opening(points)
    center = np.asarray(opening["center_base_m"])
    axes = np.asarray(opening["axes_xy"])
    half = np.asarray(opening["outer_half_m"])
    near_top = points[np.abs(points[:, 2] - center[2]) <= 0.012]
    relative = (near_top[:, :2] - center[:2]) @ axes / half
    for axis in (0, 1):
        for sign in (-1, 1):
            side = sign * relative[:, axis]
            along = relative[(side > 0.90) & (side < 1.07), 1 - axis]
            if min((along < -0.32).sum(), (along > 0.32).sum()) < 3:
                raise ValueError("实测边缘不能支持四条直线")
    inner = np.asarray(opening["inner_half_m"])
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * inner
    polygon = corners @ axes.T + center[:2]
    return {
        "relation": "inside",
        "model": "measured_rectangular_rim",
        "height_m": float(center[2]),
        "center_xy_m": center[:2].tolist(),
        "polygon_xy_m": polygon.tolist(),
        "edges": ConvexHull(polygon).equations.tolist(),
        "support_points": near_top,
        "margin_m": 0.003,
    }


def signed_edges(points_xy, region):
    """负值在观测多边形内，逐点返回最近边界的符号距离。"""
    import numpy as np

    edges = np.asarray(region["edges"])
    return (np.asarray(points_xy) @ edges[:, :2].T + edges[:, 2]).max(axis=-1)


def placement_relation(cloud, region):
    """只判断可见形体。边界不清或没有接触高度证据时返回 uncertain。"""
    import numpy as np
    from scipy.spatial import cKDTree

    if len(cloud) < 32 or not np.isfinite(cloud).all():
        raise ValueError("目标有效深度不足")
    distance = signed_edges(cloud[:, :2], region)
    margin = region["margin_m"]
    z = cloud[:, 2] - region["height_m"]
    if (distance > margin).mean() >= 0.9:
        return "outside"
    inside = (distance < -margin).mean() >= 0.95
    if region["relation"] == "inside":
        if not inside:
            return "uncertain"
        if (z < -0.005).mean() >= 0.9:
            return "inside"
        # 容器可比物体浅。要求当前实测低部也在边界内，并有足够的深度和空间覆盖。
        lower = cloud[(z < -0.012) & (distance < -margin)]
        if len(lower) >= max(48, len(cloud) * 0.15) and np.ptp(lower[:, :2], axis=0).min() >= 0.015:
            return "inside"
        return "uncertain"
    bottom = float(np.quantile(z, 0.08))
    low = cloud[z <= bottom + 0.004, :2]
    contact_inside = len(low) >= 12 and (signed_edges(low, region) < -margin).mean() >= 0.95
    if contact_inside and bottom > 0.025:
        return "above"
    if len(low) >= 12 and (signed_edges(low, region) > margin).mean() >= 0.9:
        return "outside"
    nearest = cKDTree(region["support_points"][:, :2]).query(low)[0]
    if contact_inside and -0.006 <= bottom <= 0.012 and (nearest < 0.025).mean() >= 0.6:
        return "on"
    return "uncertain"


def public_region(region):
    return {key: value for key, value in region.items() if key not in {"support_points", "edges"}}


def recheck_support_surface(points, frame):
    """把曾见的承托面投影到当前深度，区分遮挡和支持面消失。"""
    import numpy as np

    if frame is None or frame["depth"] is None:
        return None
    depth = frame["depth"]
    calibration = frame["metadata"]["calibration"]
    transform = np.asarray(calibration["T_base_from_camera"])
    optical = (points - transform[:3, 3]) @ transform[:3, :3]
    z = optical[:, 2]
    if len(z) < 64 or not np.isfinite(optical).all() or (z <= 0).any():
        return None
    projected = optical @ np.asarray(calibration["intrinsics"]).T
    pixel = np.floor(projected[:, :2] / z[:, None]).astype(int)
    in_view = ((pixel >= 0) & (pixel < depth.shape[::-1])).all(axis=1)
    column, row = pixel[in_view].T
    observed = depth[row, column]
    good = np.isfinite(observed) & (observed > 0)
    offset = observed - z[in_view]
    same = np.count_nonzero(good & (np.abs(offset) <= 0.003)) / len(z)
    occluded = np.count_nonzero(good & (offset < -0.003)) / len(z)
    if same < 0.30 or same + occluded < 0.99:
        return None
    return dict(confirmed_fraction=same, occluded_fraction=occluded)


def visual_release_region(points, region):
    """从可见点云估计持物中心和释放参考点，不把净空预测作为执行条件。"""
    import numpy as np

    # 忽略掩码边缘混入的少量背景。支撑面选内部实测点，开口选内部中心。
    center = np.quantile(points[:, :2], [0.05, 0.95], axis=0).mean(axis=0)
    polygon = np.asarray(region["polygon_xy_m"])
    target = (polygon.min(axis=0) + polygon.max(axis=0)) / 2
    if region["relation"] == "on":
        xy = region["support_points"][:, :2]
        target = xy[np.argmin(np.linalg.norm(xy - target, axis=1))]
    elif signed_edges(target, region) >= 0:
        target = polygon.mean(axis=0)
    return dict(
        status="PASS",
        reason="已生成可见释放参考点，净空与放置结果未检查",
        clearance_status="NOT_CHECKED",
        region=public_region(region),
        footprint_center_base_m=center.tolist(),
        candidates=[
            dict(point_base_m=[*target.tolist(), region["height_m"]], point_kind="visual_release")
        ],
    )


def placement_candidates(runtime, reference_id, candidate_id, relation):
    """在实际可见区域内找净空，按候选的可见足迹留余量。"""
    return placement_from_observation(runtime, reference_id, candidate_id, relation)


def placement_from_observation(runtime, reference_id, candidate_id, relation, prepared_region=None):
    """宿主闭环可以复用已在当前图中确认的静止支撑区。"""
    import numpy as np

    from roz.tools.perception.common.measurement import read_points

    result = {
        "status": "UNKNOWN",
        "candidates": [],
        "reference_id": reference_id,
        "candidate_id": candidate_id,
        "relation": relation,
    }
    try:
        ref = runtime.measurements.for_planning(reference_id)
        item = runtime.measurements.for_planning(candidate_id)
        if ref is item:
            raise ValueError("物体与目的地须有独立的测量")
        region = (
            prepared_region
            if prepared_region is not None
            else placement_region(read_points(runtime, ref), relation)
        )
        points = read_points(runtime, item)
        if getattr(runtime, "visual_execution", False):
            result.update(visual_release_region(points, region))
            event = runtime.event("placement_candidates", result=result)
            return {**result, "evidence_event": event["id"]}
        xy = points[:, :2]
        if relation == "on":
            # 宽口、窄底的物体可以跨出支撑边缘。用底部可见截面估计其接触足迹。
            base = points[points[:, 2] <= np.quantile(points[:, 2], 0.12) + 0.004, :2]
            if len(base) >= 24 and np.ptp(base, axis=0).min() >= 0.006:
                xy = base
                result["footprint"] = "visible_support_band"
        center = np.mean(np.quantile(xy, [0.02, 0.98], axis=0), axis=0)
        footprint = xy - center
        result["footprint_center_base_m"] = center.tolist()
        radius = float(np.quantile(np.linalg.norm(footprint, axis=1), 0.98))
        result["footprint_radius_m"] = radius
        hull = np.array(region["polygon_xy_m"])
        lo, hi = hull.min(axis=0), hull.max(axis=0)
        x, y = np.meshgrid(np.linspace(lo[0], hi[0], 11), np.linspace(lo[1], hi[1], 11))
        grid = np.column_stack((x.ravel(), y.ravel()))
        # 沿每条边的法线估计可见足迹的独立余量，保留细长物体的方向。
        edges = np.asarray(region["edges"])
        normals = edges[:, :2].T
        extent = np.quantile(footprint @ normals, 0.98, axis=0)
        clearance = -(grid @ normals + edges[:, 2] + extent).max(axis=1) - region["margin_m"]
        if relation == "on":
            from scipy.spatial import cKDTree

            surface = cKDTree(region["support_points"][:, :2]).query(grid)[0]
            clearance[surface > 0.009] = -1
        for index in np.argsort(-clearance, kind="stable")[:5]:
            if clearance[index] <= 0:
                break
            result["candidates"].append(
                {
                    "point_base_m": [*grid[index].tolist(), region["height_m"]],
                    "point_kind": "opening_entry" if relation == "inside" else "support_contact",
                    "remaining_clearance_m": float(clearance[index]),
                }
            )
        result["region"] = public_region(region)
        if result["candidates"]:
            result.update(
                status="PASS", reason="按可见足迹与目的地区域找到候选。执行前检查可达与碰撞"
            )
        else:
            result["reason"] = "观测范围内未找到有足够净空的候选"
    except (ValueError, OSError, KeyError) as exc:
        result["reason"] = (
            str(exc) if isinstance(exc, ValueError) else "缺少可复核的目的地或物体测量"
        )
    event = runtime.event("placement_candidates", result=result)
    return {**result, "evidence_event": event["id"]}
