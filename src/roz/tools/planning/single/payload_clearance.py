"""从额外净空带内沿共同外法向退让，不越过测量误差覆盖的表面。"""


def clearance_motion(held):
    """给已复核持物的当前净空点求一个短移方向，接触实测面时停止。"""
    import numpy as np

    if held.planes is None or held.trial_origin is not None:
        return None
    position, rotation = held._pose()
    ids, relative = held.contact_candidates(position, rotation)
    gaps = relative @ held.planes[:, :3].T + held.planes[:, 3]
    active = (gaps <= (held.margin[ids] + held.padding)[:, None]).all(axis=1)
    ids, gaps = ids[active], gaps[active]
    if not 1 <= len(ids) <= 24:
        return None
    faces = gaps.argmax(axis=1)
    initial = gaps[np.arange(len(ids)), faces]
    measured_clearance = initial - held.margin[ids]
    if (measured_clearance < 0.0025).any():
        return None
    normals = held.planes[faces, :3] @ rotation.T
    direction = -normals.mean(axis=0)
    magnitude = np.linalg.norm(direction)
    if magnitude < 1e-6:
        return None
    direction /= magnitude
    gain = -normals @ direction
    if (gain < 0.3).any():
        return None
    distance = max(0.012, float(((held.padding - measured_clearance + 0.006) / gain).max()))
    if distance > 0.022:
        return None
    return {
        "position": position.tolist(),
        "rotation": rotation.tolist(),
        "direction": direction.tolist(),
        "distance_m": distance,
        "points": [
            {"xyz": held.points[i].tolist(), "face": int(face), "gap_m": float(gap)}
            for i, face, gap in zip(ids, faces, initial)
        ],
    }


def separating_points(held, clearance, position, rotation, ids, gaps):
    """只允许原始净空点保持分离，其他点继续按正常碰撞规则检查。"""
    import numpy as np

    delta = position - clearance["position"]
    direction = np.asarray(clearance["direction"])
    progress = float(delta @ direction)
    allowed = np.zeros(len(ids), dtype=bool)
    if (
        not -0.00025 <= progress <= clearance["distance_m"] + 0.003
        or np.linalg.norm(delta - progress * direction) > 0.003
        or 3 - np.trace(np.asarray(clearance["rotation"]).T @ rotation) > 0.0001
    ):
        return allowed
    visual = clearance.get("visual_trial", False)
    if visual:
        minimum_gap = np.maximum(-0.004, -held.margin[ids] / 2)
    else:
        minimum_gap = 0.0001 if clearance.get("trial_retreat") else held.margin[ids] + 0.002
    tolerance = 0.0007 if visual else 0.00025
    for point in clearance["points"]:
        same = (held.points[ids] == point["xyz"]).all(axis=1)
        gap = gaps[:, point["face"]]
        allowed |= same & (gap >= point["gap_m"] - tolerance) & (gap >= minimum_gap)
    return allowed


def trial_retreat(held):
    """为试抬起点的少量余量冲突找单调远离的短上撤方向。"""
    import numpy as np

    if held.planes is None or held.trial_origin is None:
        return None
    position, rotation = held._pose()
    ids, relative = held.contact_candidates(position, rotation)
    gaps = relative @ held.planes[:, :3].T + held.planes[:, 3]
    margin = held.margin[ids] + held.padding
    active = (gaps <= margin[:, None]).all(axis=1)
    ids, gaps, margin = ids[active], gaps[active], margin[active]
    if not 1 <= len(ids) <= 12:
        return None
    faces = gaps.argmax(axis=1)
    initial = gaps[np.arange(len(ids)), faces]
    if (initial < 0.0002).any():
        return None
    normals = held.planes[faces, :3] @ rotation.T
    angles = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    horizontal = np.column_stack((np.cos(angles), np.sin(angles)))
    directions = np.concatenate(
        [
            np.column_stack((horizontal * np.sqrt(1 - rise**2), np.full(len(angles), rise)))
            for rise in (0.25, 0.40, 0.60, 0.80)
        ]
    )
    gain = -directions @ normals.T
    lengths = np.where(
        (gain >= 0.25).all(axis=1),
        ((margin + 0.002 - initial) / np.maximum(gain, 0.25)).max(axis=1),
        np.inf,
    )
    best = lengths.argmin()
    if lengths[best] > 0.029:
        return None
    return {
        "trial_retreat": True,
        "position": position.tolist(),
        "rotation": rotation.tolist(),
        "direction": directions[best].tolist(),
        "distance_m": float(lengths[best]),
        "points": [
            {"xyz": held.points[i].tolist(), "face": int(face), "gap_m": float(gap)}
            for i, face, gap in zip(ids, faces, initial, strict=True)
        ],
    }


def visual_trial_clearance(held):
    """只跟踪起点包络的少数边缘疑点。新增障碍继续按原模型检查。"""
    import numpy as np

    if held is None or held.planes is None or held.trial_origin is None:
        return None
    position, rotation = held._pose()
    ids, local = held.contact_candidates(position, rotation)
    gaps = local @ held.planes[:, :3].T + held.planes[:, 3]
    active = (gaps <= (held.margin[ids] + held.padding)[:, None]).all(axis=1)
    ids, gaps = ids[active], gaps[active]
    if not 1 <= len(ids) <= 24:
        return None
    faces = gaps.argmax(axis=1)
    signed = gaps[np.arange(len(ids)), faces]
    if (signed < -0.003).any() or (signed < -held.margin[ids] / 2).any():
        return None
    return dict(
        visual_trial=True,
        position=position.tolist(),
        rotation=rotation.tolist(),
        direction=[0.0, 0.0, 1.0],
        distance_m=0.019,
        points=[
            dict(xyz=held.points[i].tolist(), face=int(face), gap_m=float(gap))
            for i, face, gap in zip(ids, faces, signed, strict=True)
        ],
    )
