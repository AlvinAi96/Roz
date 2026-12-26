"""比较同一可见部件相对参照物的位移，复用已有 RGB-D 局部测量。"""

import math

from roz.contracts import Check, Verdict


def relative_motion(session, predicate):
    events = [
        predicate.get(key)
        for key in (
            "object_before",
            "reference_before",
            "object_after",
            "reference_after",
        )
    ]
    if any(type(event) is not int for event in events):
        raise ValueError("需要四个局部测量事件编号")
    threshold = predicate.get("min_translation", 0.02)
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("可见移动距离须为正数，单位为米")
    rows = [session.sensing.measurements.get(event) for event in events]
    if any(not row or row["status"] != "PASS" or row["branch"] != session.branch for row in rows):
        return Check(Verdict.UNKNOWN, "缺少同分支、可用的前后局部测量")
    a, b, c, d = rows
    if not (
        events[0] != events[1]
        and events[2] != events[3]
        and a["capture_id"] == b["capture_id"]
        and c["capture_id"] == d["capture_id"]
        and a["scene_revision"]
        == b["scene_revision"]
        < c["scene_revision"]
        == d["scene_revision"]
        == session.scene_revision
    ):
        return Check(Verdict.UNKNOWN, "每组需使用同帧，且末帧须是当前现场")
    cameras = [
        row.get("camera")
        or session.sensing.captures.get(row["capture_id"], {}).get("metadata", {}).get("camera")
        for row in (a, c)
    ]
    if not cameras[0] or cameras[0] != cameras[1]:
        return Check(Verdict.UNKNOWN, "需要同一视角的前后画面")
    pa, pb, pc, pd = (row["surface"]["median_world"] for row in rows)
    delta = [z - w - (x - y) for x, y, z, w in zip(pa, pb, pc, pd)]
    amount = math.hypot(*delta)
    margin = 0.005
    status = (
        Verdict.PASS
        if amount >= threshold + margin
        else Verdict.FAIL
        if amount < threshold - margin
        else Verdict.UNKNOWN
    )
    return Check(
        status,
        "指定可见局部相对位移估计",
        {
            "events": events,
            "displacement_m": amount,
            "delta_world_m": delta,
            "min_translation_m": threshold,
            "indeterminate_margin_m": margin,
        },
    )
