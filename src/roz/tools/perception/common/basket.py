"""根据实测的顶部边框拟合水平矩形开口，不预设容器位置、尺寸或方向。"""


def fit_opening(points):
    """对水平截面枚举转角，以稳健分位数确定各边。缺边、实心顶面和深度缺失都拒绝。"""
    import numpy as np

    points = np.asarray(points, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or len(points) < 128
        or not np.isfinite(points).all()
    ):
        raise ValueError("容器三维点不足")
    base, top = np.quantile(points[:, 2], [0.02, 0.98])
    if top - base < 0.035:
        raise ValueError("未测到足够高度的侧面")
    rim = points[np.abs(points[:, 2] - top) <= 0.012, :2]
    if len(rim) < 80:
        raise ValueError("开口边缘点不足")
    best = None
    for theta in np.deg2rad(np.arange(90)):
        c, s = np.cos(theta), np.sin(theta)
        axes = np.array([[c, -s], [s, c]])
        xy = rim @ axes
        low, high = np.quantile(xy, [0.015, 0.985], axis=0)
        half = (high - low) / 2
        area = half.prod()
        if best is None or area < best[0]:
            best = (area, axes, xy, (low + high) / 2, half)
    _, axes, xy, mid, half = best
    if half.min() < 0.025 or half.max() > 5 * half.min():
        raise ValueError("无法确认二维开口")
    relative = (xy - mid) / half
    if (np.max(np.abs(relative), axis=1) < 0.65).mean() > 0.04:
        raise ValueError("中心存在较多高处点，疑似封闭或遮挡")
    counts = []
    thickness = []
    for axis in (0, 1):
        for sign in (-1, 1):
            side = sign * relative[:, axis]
            span = relative[:, 1 - axis]
            ok = (side > 0.65) & (side <= 1.05) & (np.abs(span) < 0.9)
            # 每边都要求横跨中点，防止只用三个角推测第四条边。
            if ok.sum() < 10 or (span[ok] < -0.15).sum() < 3 or (span[ok] > 0.15).sum() < 3:
                raise ValueError("开口四边可见范围不足")
            counts.append(int(ok.sum()))
            thickness.append(float(np.quantile(1 - side[ok], 0.95) * half[axis]))
    inner = half - np.max(np.reshape(thickness, (2, 2)), axis=1) - 0.003
    if inner.min() <= 0.01:
        raise ValueError("测得开口过窄")
    return dict(
        center_base_m=[*(axes @ mid).tolist(), float(top)],
        axes_xy=axes.tolist(),
        outer_half_m=half.tolist(),
        inner_half_m=inner.tolist(),
        visible_low_m=float(base),
        side_points=counts,
        frame="base",
        scope="仅估计矩形口沿，容器底部和内部障碍未知",
    )


def basket_opening(session, candidate_id):
    """只用当前分支和当前场景版本的候选规划放置。"""
    from roz.tools.perception.common.measurement import read_points

    result = dict(status="UNKNOWN", candidate_id=candidate_id)
    try:
        item = session.measurements.for_planning(candidate_id)
        result["obs_id"] = item["obs_id"]
        opening = fit_opening(read_points(session, item))
        result.update(status="PASS", reason="四侧可见，已测量矩形开口", **opening)
    except ValueError as exc:
        result["reason"] = str(exc)
    except OSError:
        result["reason"] = "无法读取容器点云"
    event = session.event("basket_opening", result=result)
    return {**result, "evidence_event": event["id"]}
