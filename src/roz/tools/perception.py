"""用标定矩阵把可见深度像素投影到三维，保留点云与掩码。"""

import math
from collections import deque


def measure_region(rgb, depth_m, calibration, bbox_xyxy, seed_xy=None):
    """Pixel ROI with optional RGB/depth region growing. Identity is not verified.

    A user/model selects pixels from the camera image; the algorithm has no task
    names, color-to-object mapping, asset dimensions, or hidden-state access.
    """
    import numpy as np

    rgb = np.asarray(rgb)
    depth = np.asarray(depth_m, dtype=float)
    if rgb.dtype != np.uint8 or rgb.shape != (*depth.shape, 3) or depth.ndim != 2:
        raise ValueError("expected uint8 RGB and matching metric depth")
    validate_calibration(calibration, depth.shape)
    if (
        not isinstance(bbox_xyxy, list)
        or len(bbox_xyxy) != 4
        or any(type(x) is not int for x in bbox_xyxy)
    ):
        raise ValueError("bbox requires four integer pixel coordinates")
    x0, y0, x1, y1 = bbox_xyxy
    h, w = depth.shape
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError("bbox outside image")
    mask = np.zeros(depth.shape, dtype=bool)
    mask[y0:y1, x0:x1] = True
    method = "agent_selected_image_roi"
    if seed_xy is not None:
        if (
            not isinstance(seed_xy, list)
            or len(seed_xy) != 2
            or any(type(x) is not int for x in seed_xy)
        ):
            raise ValueError("seed requires integer x,y pixels")
        x, y = seed_xy
        if not x0 <= x < x1 or not y0 <= y < y1:
            raise ValueError("seed must lie in bbox")
        color = rgb[y, x].astype(float)
        z = depth[y, x]
        candidate = (
            mask
            & (np.linalg.norm(rgb.astype(float) - color, axis=2) <= 65.0)
            & (np.abs(depth - z) <= 0.06)
        )
        groups = components(candidate)
        mask[:] = False
        for group in groups:
            if (y, x) in group:
                rows, cols = np.array(group).T
                mask[rows, cols] = True
                break
        method = "image_selected_seed_rgb_depth_region_growing"
    valid = mask & np.isfinite(depth) & (depth > 0) & (depth < 10)
    points, _ = unproject(depth, valid, calibration)
    count = int(mask.sum())
    ratio = len(points) / max(1, count)
    reasons = []
    if len(points) < 16:
        reasons.append("too few valid depth points")
    if ratio < 0.85:
        reasons.append("insufficient valid depth coverage")
    clipped = bool(mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any())
    if clipped:
        reasons.append("region touches image boundary")
    result = {
        "status": "UNKNOWN" if reasons else "PASS",
        "reason": "; ".join(reasons) or "measurement gates satisfied",
        "source": "selected camera pixels + metric depth; no object-state lookup",
        "frame": "world",
        "units": "meters",
        "quality": {
            "method": method,
            "bbox_xyxy": bbox_xyxy,
            "seed_xy": seed_xy,
            "mask_pixels": count,
            "valid_depth_points": len(points),
            "valid_depth_ratio": ratio,
            "touches_image_border": clipped,
            "uncertainty": "visible surface only; no calibrated probability; ROI identity is agent interpretation",
        },
    }
    if len(points):
        result["surface"] = {
            "median_world": np.median(points, axis=0).tolist(),
            "visible_aabb_min": points.min(axis=0).tolist(),
            "visible_aabb_max": points.max(axis=0).tolist(),
            "dimensions_lower_bound": np.ptp(points, axis=0).tolist(),
            "interpretation": "partial visible surface, not full object pose or hidden geometry",
        }
    return result, mask, points


def validate_calibration(calibration, shape):
    import numpy as np

    height, width = shape
    if calibration.get("width") != width or calibration.get("height") != height:
        raise ValueError("image dimensions do not match calibration")
    if (
        calibration.get("camera_convention") != "mujoco_opengl"
        or calibration.get("image_origin") != "top_left"
    ):
        raise ValueError("expected OpenGL camera axes and top-left image origin")
    intrinsic = np.asarray(calibration["intrinsics"], dtype=float)
    rotation = np.asarray(calibration["world_rotation"], dtype=float)
    position = np.asarray(calibration["world_position"], dtype=float)
    if intrinsic.shape != (3, 3) or rotation.shape != (3, 3) or position.shape != (3,):
        raise ValueError("invalid calibration shape")
    if not all(np.isfinite(v).all() for v in (intrinsic, rotation, position)):
        raise ValueError("calibration must be finite")
    if intrinsic[0, 0] <= 0 or intrinsic[1, 1] <= 0:
        raise ValueError("focal lengths must be positive")
    if not np.allclose(intrinsic[2], [0, 0, 1]) or not np.allclose(
        intrinsic[:2, :2], np.diag(np.diag(intrinsic[:2, :2]))
    ):
        raise ValueError("only standard zero-skew pinhole intrinsics supported")
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-7) or not math.isclose(
        float(np.linalg.det(rotation)), 1.0, abs_tol=1e-7
    ):
        raise ValueError("camera rotation must be a proper rotation")
    return intrinsic, rotation, position


def unproject(depth_m, mask, calibration):
    """Return visible world surface points and corresponding pixel coordinates."""
    import numpy as np

    depth_m = np.asarray(depth_m, dtype=float)
    mask = np.asarray(mask, dtype=bool)
    if depth_m.ndim != 2 or mask.shape != depth_m.shape:
        raise ValueError("depth and mask must be matching 2-D arrays")
    k, rotation, position = validate_calibration(calibration, depth_m.shape)
    rows, cols = np.nonzero(mask & np.isfinite(depth_m) & (depth_m > 0))
    z = depth_m[rows, cols]
    # Depth is axial distance, not Euclidean ray distance. OpenGL -Z is forward.
    x = (cols + 0.5 - k[0, 2]) * z / k[0, 0]
    y = -(rows + 0.5 - k[1, 2]) * z / k[1, 1]
    points = np.column_stack((x, y, -z)) @ rotation.T + position
    return points, np.column_stack((rows, cols))


def components(mask):
    """Four-connected components; avoid requiring a heavy vision dependency."""
    import numpy as np

    seen = np.zeros_like(mask, dtype=bool)
    height, width = mask.shape
    found = []
    for row, col in zip(*np.nonzero(mask)):
        if seen[row, col]:
            continue
        pixels = []
        queue = deque([(int(row), int(col))])
        seen[row, col] = True
        while queue:
            r, c = queue.popleft()
            pixels.append((r, c))
            for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if 0 <= rr < height and 0 <= cc < width and mask[rr, cc] and not seen[rr, cc]:
                    seen[rr, cc] = True
                    queue.append((rr, cc))
        found.append(pixels)
    return sorted(found, key=len, reverse=True)


def measure_color(rgb, depth_m, calibration, color="red", min_points=16, max_depth_m=10.0):
    """Return a JSON measurement plus its mask and visible surface point cloud.

    PASS describes the configured measurement gates, not graspability, object
    identity, complete dimensions, or a physical subtask result.
    """
    import numpy as np

    rgb, depth_m = np.asarray(rgb), np.asarray(depth_m, dtype=float)
    if (
        rgb.ndim != 3
        or rgb.shape[2] != 3
        or rgb.shape[:2] != depth_m.shape
        or rgb.dtype != np.uint8
    ):
        raise ValueError("expected uint8 RGB and matching metric depth")
    validate_calibration(calibration, depth_m.shape)
    if isinstance(min_points, bool) or not isinstance(min_points, int) or min_points < 3:
        raise ValueError("min_points must be an integer >=3")
    if not math.isfinite(max_depth_m) or max_depth_m <= 0:
        raise ValueError("max_depth_m must be positive and finite")
    if color not in ("red", "green", "blue"):
        raise ValueError("supported colors: red, green, blue")
    channel = ("red", "green", "blue").index(color)
    values = rgb.astype(float)
    primary = values[:, :, channel]
    other = np.max(np.delete(values, channel, axis=2), axis=2)
    candidate = (primary >= 45) & (primary >= other * 1.4) & (primary - other >= 20)
    groups = components(candidate)
    mask = np.zeros(depth_m.shape, dtype=bool)
    quality = {
        "method": "dominant_color_connected_component",
        "color": color,
        "thresholds": {"min_channel": 45, "dominance_ratio": 1.4, "min_channel_gap": 20},
        "components": len(groups),
        "component_pixels": [len(g) for g in groups[:8]],
        "minimum_points": min_points,
        "maximum_depth_m": max_depth_m,
        "uncertainty": "No calibrated probabilistic confidence; visible surface only",
    }
    reasons = []
    if not groups:
        quality.update(mask_pixels=0, valid_depth_points=0, valid_depth_ratio=0.0)
        return (
            {"status": "UNKNOWN", "reason": "no color component", "quality": quality},
            mask,
            np.empty((0, 3)),
        )
    rows, cols = np.array(groups[0]).T
    mask[rows, cols] = True
    clipped = bool(
        (rows == 0).any()
        or (rows == mask.shape[0] - 1).any()
        or (cols == 0).any()
        or (cols == mask.shape[1] - 1).any()
    )
    valid = mask & np.isfinite(depth_m) & (depth_m > 0) & (depth_m < max_depth_m)
    points, _ = unproject(depth_m, valid, calibration)
    ratio = len(points) / len(groups[0])
    ambiguous = len(groups) > 1 and len(groups[1]) >= len(groups[0]) * 0.5
    quality.update(
        mask_pixels=len(groups[0]),
        valid_depth_points=len(points),
        valid_depth_ratio=ratio,
        touches_image_border=clipped,
        ambiguous=ambiguous,
        bbox_xyxy=[int(cols.min()), int(rows.min()), int(cols.max() + 1), int(rows.max() + 1)],
    )
    if len(points) < min_points:
        reasons.append("too few valid depth points")
    if ratio < 0.85:
        reasons.append("insufficient valid depth coverage")
    if clipped:
        reasons.append("component touches image boundary")
    if ambiguous:
        reasons.append("multiple comparable color components")
    result = {
        "status": "UNKNOWN" if reasons else "PASS",
        "reason": "; ".join(reasons) or "measurement gates satisfied",
        "quality": quality,
        "frame": "world",
        "units": "meters",
        "source": "RGB color mask + calibrated metric depth; no object-state lookup",
    }
    if len(points):
        result["surface"] = {
            "median_world": np.median(points, axis=0).tolist(),
            "visible_aabb_min": np.min(points, axis=0).tolist(),
            "visible_aabb_max": np.max(points, axis=0).tolist(),
            "dimensions_lower_bound": np.ptp(points, axis=0).tolist(),
            "interpretation": "Observed surface, not full object center or full dimensions",
        }
    return result, mask, points
