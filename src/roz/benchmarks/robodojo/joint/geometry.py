"""Bounded geometry queries, from camera calibration and agent-selected pixels only."""

import numpy as np
from .base import CAMERAS


def calibration(env, motion):
    """固定机位使用安装参数，腕部相机叠加编码器正运动学。"""
    from scipy.spatial.transform import Rotation
    from roz.functions.kinematics.hardware_fk import transform

    c = env.camera_manager
    names = list(c.camera_names[0])
    result = {}
    for name in CAMERAS:
        cfg = c.camera_config[name].camera
        ori = list(cfg.ori)
        rot = (
            Rotation.from_euler("XYZ", ori, degrees=True)
            if len(ori) == 3
            else Rotation.from_quat(np.roll(ori, -1))
        )
        pose = transform(list(cfg.pos), rot)
        if name != "cam_head":
            pose = motion.link(name.split("_")[1], "camera") @ pose
        result[name] = [c.get_camera_intrinsics(names.index(name), 0).tolist(), pose.tolist()]
    return result


def ray(cal, p):
    if not isinstance(p, list) or len(p) != 3 or type(p[0]) is not int or not 0 <= p[0] <= 2:
        raise ValueError("camera index")
    i, u, v = p
    if not 0 <= u < 640 or not 0 <= v < 480:
        raise ValueError("pixel bounds")
    k, t = map(np.asarray, cal[CAMERAS[i]])
    if k[0, 0] < 100 or t.shape != (4, 4) or not np.isfinite(t).all():
        raise ValueError("calibration")
    d = t[:3, :3] @ (np.linalg.solve(k, [u, v, 1]) * [1, -1, -1])
    return t[:3, 3], d / np.linalg.norm(d)


def locate(cal, query):
    if not isinstance(query, list) or len(query) != 2:
        raise ValueError("pair required")
    a, d = ray(cal, query[0])
    if not isinstance(query[1], list) or not query[1] or query[0][0] == query[1][0]:
        raise ValueError("two distinct cameras required")
    b, e = ray(cal, query[1])
    if abs(d @ e) > 0.985:
        raise ValueError("insufficient parallax")
    s, t = np.linalg.lstsq(np.stack((d, -e), axis=1), b - a, rcond=None)[0]
    if not (0 < s < 3 and 0 < t < 3):
        raise ValueError("bad intersection")
    x, y = a + d * s, b + e * t
    gap = float(np.linalg.norm(x - y))
    if gap > 0.025:
        raise ValueError("rays disagree")
    return dict(xyz=((x + y) / 2).round(4).tolist(), gap_mm=round(gap * 1000, 2))


def measure(cal, queries):
    if not isinstance(queries, list) or not 1 <= len(queries) <= 12:
        raise ValueError("1..12 queries")
    result = []
    for q in queries:
        try:
            result.append(locate(cal, q))
        except (ValueError, TypeError, OverflowError, np.linalg.LinAlgError) as ex:
            result.append(dict(error=str(ex)[:80]))
    return result


def shift(pose, sign=1):
    """X5 link6 to jaw center, +X in the tool frame. sign=-1 inverts."""
    a = np.array(pose, dtype=float)
    w, x, y, z = a[3:] / np.linalg.norm(a[3:])
    a[:3] += (
        sign
        * 0.1501
        * np.array([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)])
    )
    return a.tolist()


def flange(cmd):
    return {k: shift(v, -1) if k in ("left", "right") else v for k, v in cmd.items()}
