"""用两条已标定的像素射线估计用户选择的可见特征点。"""

import math

from roz.contracts import finite_vector


def triangulate(calibration_a, pixel_xy_a, calibration_b, pixel_xy_b):
    import numpy as np

    from roz.tools.perception.common.perception import validate_calibration

    rays = []
    origins = []
    views = []
    for calibration, pixel in ((calibration_a, pixel_xy_a), (calibration_b, pixel_xy_b)):
        k, rotation, position = validate_calibration(
            calibration, (calibration["height"], calibration["width"])
        )
        x, y = finite_vector(pixel, 2)
        if not 0 <= x < calibration["width"] or not 0 <= y < calibration["height"]:
            raise ValueError("matched pixel outside image")
        ray = (
            np.array([(x + 0.5 - k[0, 2]) / k[0, 0], -(y + 0.5 - k[1, 2]) / k[1, 1], -1.0])
            @ rotation.T
        )
        rays.append(ray / np.linalg.norm(ray))
        origins.append(position)
        views.append((k, rotation, position, [x, y]))
    baseline = float(np.linalg.norm(origins[1] - origins[0]))
    angle = math.acos(float(np.clip(abs(rays[0] @ rays[1]), 0, 1)))
    distances, _, rank, _ = np.linalg.lstsq(
        np.column_stack((rays[0], -rays[1])), origins[1] - origins[0], rcond=None
    )
    endpoints = [origins[i] + rays[i] * distances[i] for i in (0, 1)]
    point = (endpoints[0] + endpoints[1]) / 2
    gap = float(np.linalg.norm(endpoints[0] - endpoints[1]))
    errors = []
    for k, rotation, position, pixel in views:
        local = (point - position) @ rotation
        z = -local[2]
        if z <= 0:
            errors.append(None)
        else:
            projected = np.array(
                [k[0, 0] * local[0] / z + k[0, 2] - 0.5, -k[1, 1] * local[1] / z + k[1, 2] - 0.5]
            )
            errors.append(float(np.linalg.norm(projected - pixel)))
    reasons = []
    if baseline < 0.03:
        reasons.append("insufficient camera baseline")
    if rank < 2 or angle < math.radians(5):
        reasons.append("weak/degenerate ray angle")
    if any(x <= 0 for x in distances) or any(x is None for x in errors):
        reasons.append("intersection not in front of both cameras")
    if gap > 0.02:
        reasons.append("matched rays disagree in metric space")
    if any(x is not None and x > 3 for x in errors):
        reasons.append("reprojection error exceeds 3 pixels")
    return {
        "status": "UNKNOWN" if reasons else "PASS",
        "reason": "; ".join(reasons) or "stereo geometry gates satisfied",
        "point_world": point.tolist(),
        "frame": "world",
        "units": "meters",
        "source": "two selected RGB feature rays + declared camera calibration; no rendered depth",
        "quality": {
            "camera_baseline_m": baseline,
            "ray_angle_deg": math.degrees(angle),
            "ray_gap_m": gap,
            "reprojection_error_px": errors,
            "uncertainty": "pixel matching identity is agent interpretation; no full object extent or calibrated probability",
        },
    }
