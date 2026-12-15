"""由实测表面拟合支撑区和容器开口，供候选生成和落点核对共用。"""

def placement_region(points, relation):
    """拟合水平支撑面或大致水平的连续闭合口沿。覆盖有缺口则保留未知。"""
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    points = np.asarray(points, dtype=float)
    if len(points) < 48 or points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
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
    return {"relation": relation, "height_m": height, "center_xy_m": center.tolist(),
            "polygon_xy_m": polygon.tolist(), "edges": hull.equations.tolist(),
            "support_points": surface, "margin_m": 0.006}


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
        return "inside" if inside and (z < -0.005).mean() >= 0.9 else "uncertain"
    bottom = float(np.quantile(z, 0.08))
    low = cloud[z <= bottom + 0.004, :2]
    if inside and bottom > 0.025:
        return "above"
    nearest = cKDTree(region["support_points"][:, :2]).query(low)[0]
    if inside and -0.006 <= bottom <= 0.012 and (nearest < 0.025).mean() >= 0.6:
        return "on"
    return "uncertain"


def public_region(region):
    return {key: value for key, value in region.items() if key not in {"support_points", "edges"}}


def placement_candidates(runtime, reference_id, candidate_id, relation):
    """在实际可见区域内找净空，按候选的可见足迹留余量。"""
    import numpy as np

    from roz.tools.measurement import read_points

    result = {"status": "UNKNOWN", "candidates": [], "reference_id": reference_id,
              "candidate_id": candidate_id, "relation": relation}
    try:
        ref = runtime.measurements.for_planning(reference_id)
        item = runtime.measurements.for_planning(candidate_id)
        if ref is item:
            raise ValueError("物体与目的地须有独立的测量")
        region = placement_region(read_points(runtime, ref), relation)
        points = read_points(runtime, item)
        xy = points[:, :2]
        radius = float(np.quantile(np.linalg.norm(xy - np.median(xy, axis=0), axis=1), 0.98))
        hull = np.array(region["polygon_xy_m"])
        lo, hi = hull.min(axis=0), hull.max(axis=0)
        x, y = np.meshgrid(np.linspace(lo[0], hi[0], 11), np.linspace(lo[1], hi[1], 11))
        grid = np.column_stack((x.ravel(), y.ravel()))
        clearance = -signed_edges(grid, region) - region["margin_m"] - radius
        if relation == "on":
            from scipy.spatial import cKDTree

            surface = cKDTree(region["support_points"][:, :2]).query(grid)[0]
            clearance[surface > 0.009] = -1
        for index in np.argsort(-clearance, kind="stable")[:5]:
            if clearance[index] <= 0:
                break
            result["candidates"].append({
                "point_base_m": [*grid[index].tolist(), region["height_m"]],
                "point_kind": "opening_entry" if relation == "inside" else "support_contact",
                "remaining_clearance_m": float(clearance[index]),
            })
        result["region"] = public_region(region)
        if result["candidates"]:
            result.update(status="PASS", reason="按可见足迹与目的地区域找到候选。执行前检查可达与碰撞")
        else:
            result["reason"] = "观测范围内未找到有足够净空的候选"
    except (ValueError, OSError, KeyError) as exc:
        result["reason"] = str(exc) if isinstance(exc, ValueError) else "缺少可复核的目的地或物体测量"
    event = runtime.event("placement_candidates", result=result)
    return {**result, "evidence_event": event["id"]}
