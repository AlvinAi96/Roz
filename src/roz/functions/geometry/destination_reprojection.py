"""用新机位的公开深度复核已量得的容器口沿，并重建当前可见区域。"""

from roz.tools.verification.common.destination_identity import projection_agreement
from roz.tools.perception.common.measurement import visible_points
from roz.tools.planning.common.placement_geometry import placement_region, signed_edges


def covered_rim(region, frames):
    """每条边的两端分别要有可靠的深度支持，且不能被明确净空反证。"""
    import numpy as np

    edges = np.asarray(region["edges"])
    surface = np.asarray(region["support_points"])
    relative = surface[:, :2] - region["center_xy_m"]
    distance = np.abs(surface[:, :2] @ edges[:, :2].T + edges[:, 2])
    nearest = distance.argmin(axis=1)
    supported = []
    for index, normal in enumerate(edges[:, :2]):
        along = relative @ np.array([-normal[1], normal[0]])
        on_edge = (nearest == index) & (distance[:, index] <= 0.012)
        for sign in (-1, 1):
            side = surface[on_edge & (sign * along > 0.010)]
            cells = np.unique(np.floor(side / 0.004), axis=0, return_index=True)[1]
            points = side[cells]
            agrees = np.zeros(len(points), dtype=bool)
            for frame in frames:
                positive, contradiction = projection_agreement(
                    points,
                    frame["depth"],
                    frame["metadata"],
                    missing_contradiction=0.0,
                )
                if contradiction > 0.01:
                    return None
                agrees |= positive
            if agrees.sum() < max(8, len(points) / 4):
                return None
            supported.append(int(agrees.sum()))
    return supported


def reproject_mask(points, frame):
    """从当前帧取深度一致的真实像素，保留发生变化的内容给障碍检查。"""
    import numpy as np

    calib = frame["metadata"]["calibration"]
    transform = np.asarray(calib["T_base_from_camera"])
    optical = (points - transform[:3, 3]) @ transform[:3, :3]
    z = optical[:, 2]
    uv = optical @ np.asarray(calib["intrinsics"]).T
    pixel = np.floor(uv[:, :2] / np.maximum(z[:, None], 1e-6)).astype(int)
    depth = frame["depth"]
    available = (z > 0) & ((pixel >= 0) & (pixel < depth.shape[::-1])).all(axis=1)
    x, y = pixel[available].T
    observed = depth[y, x]
    same = np.isfinite(observed) & (observed > 0) & (np.abs(observed - z[available]) <= 0.004)
    mask = np.zeros(depth.shape, dtype=bool)
    mask[y[same], x[same]] = True
    return mask


def fresh_opening(points, region, frame, additional=()):
    """只有完整篮口和新深度拟合均成立，才用本轮像素替代一次语义查询。"""
    import numpy as np

    if region["relation"] != "inside" or frame["depth"] is None:
        return None
    frames = (frame, *additional)
    edges = covered_rim(region, frames)
    if edges is None:
        return None
    clouds = []
    for current in frames:
        mask = reproject_mask(points, current)
        quality, cloud = visible_points(mask, current["depth"], current["metadata"]["calibration"])
        if quality["usable_3d"]:
            clouds.append((current, mask, cloud))
    if not clouds:
        return None
    frame, mask, _ = max(clouds, key=lambda item: len(item[2]))
    cloud = np.vstack([item[2] for item in clouds])
    try:
        current = placement_region(cloud, "inside")
    except ValueError:
        return None
    center_change = float(
        np.linalg.norm(np.subtract(current["center_xy_m"], region["center_xy_m"]))
    )
    height_change = abs(current["height_m"] - region["height_m"])
    edge_change = max(
        signed_edges(current["polygon_xy_m"], region).max(),
        signed_edges(region["polygon_xy_m"], current).max(),
    )
    if max(center_change, height_change, edge_change) > 0.006:
        return None
    return (
        mask,
        current,
        {
            "supported_rim_halves": edges,
            "observation_ids": [item[0]["metadata"]["obs_id"] for item in clouds],
            "candidate_obs_id": frame["metadata"]["obs_id"],
            "center_change_m": center_change,
            "height_change_m": height_change,
            "edge_change_m": float(edge_change),
        },
    )


def stationary_opening_support(region, frames):
    """松爪后检测已确认口沿是否仍静止。允许入篮物体遮挡一段边缘。"""
    import numpy as np

    edges = np.asarray(region["edges"])
    surface = np.asarray(region["support_points"])
    distances = np.abs(surface[:, :2] @ edges[:, :2].T + edges[:, 2])
    nearest = distances.argmin(axis=1)
    supported = []
    covers = []
    for index, normal in enumerate(edges[:, :2]):
        points = surface[(nearest == index) & (distances[:, index] <= 0.012)]
        ids = np.unique(np.floor(points / 0.004), axis=0, return_index=True)[1]
        points = points[ids]
        if len(points) < 24:
            continue
        matches = np.zeros(len(points), dtype=bool)
        cameras = set()
        for frame in frames:
            agrees, contradiction = projection_agreement(
                points,
                frame["depth"],
                frame["metadata"],
                missing_contradiction=0.0,
            )
            if contradiction > 0.01:
                return None
            matches |= agrees
            if agrees.sum() >= 12:
                cameras.add(frame["metadata"]["camera"])
        tangent = np.array([-normal[1], normal[0]])
        along = points[matches, :2] @ tangent
        if matches.sum() >= max(24, len(points) / 5) and np.ptp(along) >= 0.03:
            supported.append(index)
            covers.append(cameras)
    if len(supported) < 3 or len(set.union(*covers)) < 2:
        return None
    if np.linalg.matrix_rank(edges[supported, :2], tol=0.25) < 2:
        return None
    return supported
