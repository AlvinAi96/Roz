"""利用松爪后两帧独立证据判断是否落入容器。只描述可见区域。"""

from roz.tools.basket import fit_opening
from roz.tools.evidence import record, sample
from roz.tools.measurement import read_points


def relation(cloud, opening):
    """以口沿坐标系的内外边界留出不确定带，避免把悬空、靠边或遮挡判为放好。"""
    import numpy as np

    if len(cloud) < 32 or not np.isfinite(cloud).all():
        raise ValueError("目标有效深度不足")
    center = opening["center_base_m"]
    rel = (cloud[:, :2] - center[:2]) @ opening["axes_xy"]
    inside = (np.abs(rel) <= opening["inner_half_m"]).all(axis=1)
    outside = (np.abs(rel) > np.asarray(opening["outer_half_m"]) + 0.005).any(axis=1)
    below = cloud[:, 2] < center[2] - 0.005
    if outside.mean() >= 0.95:
        return "outside"
    if (inside & below).mean() >= 0.95:
        return "inside"
    return "uncertain"


def check_place(session, first_id, after_id, basket_id):
    """先看松爪后是否稳定，再和末帧同一场景的篮口比较。"""
    import numpy as np

    observations = []
    result = dict(status="UNKNOWN", outcome="uncertain", reason="未能确认松爪后目标的位置")
    try:
        for cid in (first_id, after_id, basket_id):
            observations.append(sample(session, cid))
        a, b, container = observations
        if b["revision"] != session.scene_revision or b["revision"] != container["revision"]:
            raise ValueError("目标或容器观测已过期")
        if (
            a["camera"] != b["camera"]
            or a["target"] != b["target"]
            or b["target"] == container["target"]
        ):
            raise ValueError("无法核对同一目标和独立容器")
        if b["step"] - a["step"] < 5 or min(a["opening"], b["opening"]) < 0.075:
            raise ValueError("需要松爪后至少间隔五步的两帧观测")
        if np.linalg.norm(np.subtract(b["point"], a["point"])) > 0.006:
            raise ValueError("可见表面仍在移动或视角发生变化")

        def points(cid):
            return read_points(session, session.measurements.candidates[cid])

        opening = fit_opening(points(basket_id))
        result["opening"] = opening
        locations = [relation(points(cid), opening) for cid in (first_id, after_id)]
        if locations == ["inside", "inside"]:
            result.update(
                status="PASS",
                outcome="inside",
                reason="松爪后两次观测均在开口内、口沿下方且可见表面稳定",
            )
        elif locations == ["outside", "outside"]:
            result.update(status="FAIL", outcome="outside", reason="松爪后两次观测均在口沿外侧")
    except ValueError as exc:
        result["reason"] = str(exc)
    except (OSError, KeyError, TypeError, IndexError):
        result["reason"] = "无法复核完整观测证据"
    result["observations"] = observations
    result["requested"] = dict(first_id=first_id, after_id=after_id, basket_id=basket_id)
    return record(session, "place_check", result)
