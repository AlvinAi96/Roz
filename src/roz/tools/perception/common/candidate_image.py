"""从当前公开观测中裁出单个分割候选，供操作者核对外观。"""


def inspect_candidate(session, candidate_id):
    """保留原像素和来源。过期、跨分支或缺失的候选返回 UNKNOWN。"""
    from PIL import Image

    if not isinstance(candidate_id, str):
        raise ValueError("需要候选编号")
    measurements = session.measurements
    item = measurements.candidates.get(candidate_id)
    frame = measurements.current(item["obs_id"]) if item else None
    if frame is None:
        return {"status": "UNKNOWN", "reason": "候选不存在或观测已过期，请重新测量"}

    meta = frame["metadata"]
    rgb = frame["rgb"]
    height, width = rgb.shape[:2]
    x0, y0, x1, y1 = item["bbox_xyxy"]
    # 保留边缘附近的少量上下文。裁切范围只来自这张图和分割框。
    margin = max(2, max(x1 - x0, y1 - y0) // 8)
    left, top = max(0, x0 - margin), max(0, y0 - margin)
    right, bottom = min(width, x1 + margin), min(height, y1 + margin)
    relative = f"artifacts/sensing/{meta['obs_id']}/{candidate_id}/candidate.png"
    path = session.records.root / relative
    if not path.exists():
        temporary = path.with_suffix(".tmp")
        Image.fromarray(rgb[top:bottom, left:right]).save(temporary, format="PNG")
        temporary.replace(path)

    result = {
        "status": "PASS",
        "candidate_id": candidate_id,
        "obs_id": meta["obs_id"],
        "camera": meta["camera"],
        "bbox_xyxy": [x0, y0, x1, y1],
        "crop_xyxy": [left, top, right, bottom],
        "capture_evidence_event": frame["event"],
        "artifacts": {"rgb": relative},
    }
    event = session.event("candidate_image", obs_id=meta["obs_id"], result=result)
    return {**result, "evidence_event": event["id"]}
