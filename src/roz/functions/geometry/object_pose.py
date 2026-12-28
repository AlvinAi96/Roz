"""可见几何代理。旋转物体时按工具坐标系中的偏移修正中心。"""

import numpy as np


def grasps(item):
    """沿可见长轴取中心和两个偏心候选，输出位置和夹持轴，不自动下探。"""
    yaw = item["axis"] or 0
    axis = np.array([np.cos(np.deg2rad(yaw)), np.sin(np.deg2rad(yaw)), 0])
    return [
        np.r_[item["center"] + k * item["span"][0] * axis, (yaw + 90) % 180].round(4).tolist()
        for k in ((0, -0.22, 0.22) if item["axis"] is not None else (0,))
    ]


def attachment(center, tcp, rotation):
    """仅在持物关系未变时使用。"""
    return rotation.T @ (np.asarray(center) - tcp)


def relations(obj, goal):
    """水平投影重叠、偏移和支撑间隙均为估计，不能证明接触。"""
    import cv2

    def rect(x):
        return (tuple(x["center"][:2]), tuple(x["span"][:2]), float(x["axis"] or 0))

    delta = np.subtract(obj["center"], goal["center"])
    area = cv2.intersectConvexConvex(cv2.boxPoints(rect(obj)), cv2.boxPoints(rect(goal)))[0]
    axis = None
    if obj["axis"] is not None and goal["axis"] is not None:
        axis = round(abs((obj["axis"] - goal["axis"] + 90) % 180 - 90), 1)
    return dict(
        offset_xy=delta[:2].round(4).tolist(),
        axis_error_deg=axis,
        coverage=round(float(np.clip(area / max(1e-9, np.prod(obj["span"][:2])), 0, 1)), 3),
        gap_z=round(float(delta[2] - (obj["span"][2] + goal["span"][2]) / 2), 4),
    )


def level_target(arm, rot, point, *, max_tilt=75.0):
    """沿基座径向改变方位时保持俯仰和滚转，避免将侧抓变成顶抓。"""
    tilt = min(max_tilt, float(np.degrees(np.arccos(np.clip(-rot[2, 0], -1, 1)))))
    if abs(tilt - 90) < 1:
        # 89° 或 91° 的实测值可能落入水平奇点附近。把整个夹爪绕横轴
        # 转回最近的可用姿态。只改倾角会放大指间轴的投影误差。
        from scipy.spatial.transform import Rotation

        safe = 89.0 if tilt <= 90 else 91.0
        axis = np.cross(rot[:, 0], [0, 0, 1])
        delta = np.deg2rad(safe - tilt) * axis / np.linalg.norm(axis)
        rot = Rotation.from_rotvec(delta).as_matrix() @ rot
        tilt = safe
    yaw = np.arctan2(rot[1, 1], rot[0, 1])
    if tilt > 3:
        approach = arm.frame([*point, 0], tilt)[:, 0]
        yaw += np.arctan2(approach[1], approach[0]) - np.arctan2(rot[1, 0], rot[0, 0])
    return float((np.degrees(yaw) + 180) % 360 - 180), tilt


def shift(control, side, point):
    """移动已夹持物体的末端，主动保持原有重力方向。"""
    if side not in control.arms or len(point) != 3 or not np.isfinite(point).all():
        raise ValueError("需要单只手与三维目标")
    arm = control.arms[side]
    q = control.read(side)
    if q[-1] >= 0.5:
        raise ValueError("需要闭合手")
    _, rot = arm.fk(q[:-1])
    # 平移保持闭爪，允许延续手动抬腕的姿态。自动放置仍在常规倾角内松开。
    yaw, tilt = level_target(arm, rot, point, max_tilt=120.0)
    targets = {s: [] for s in control.arms}
    targets[side] = [*point, yaw, float(q[-1]), tilt]
    path = control.plan(targets)
    for row in path:
        q = dict(zip(targets, np.split(row, len(targets))))[side]
        if (arm.fk(q[:-1])[1] @ rot.T)[2, 2] < 0.98:
            raise ValueError("途中姿态偏离，请缩短移动")
    return path


def placement(control, side, obj, goal, *, descending=False):
    """平面承放。按候选目标姿态迭代补偿，预检悬停、下降、原地松开。"""
    if side not in control.arms or control.grips()[side] >= 0.5:
        raise ValueError("先确认持物手已闭合")
    if obj["clipped"] or goal["clipped"] or goal["span"][2] > 0.04:
        raise ValueError("目标截断或支撑面不平，请重新观察或手动分段")
    arm = control.arms[side]
    state = {s: control.read(s).copy() for s in control.arms}
    tcp, rot = arm.fk(state[side][:-1])
    off = attachment(obj["center"], tcp, rot)
    if np.linalg.norm(off) > max(obj["span"]) * 0.8 + 0.035:
        raise ValueError("物体与手部距离过大")
    initial_yaw = float(np.degrees(np.arctan2(rot[1, 1], rot[0, 1])))
    target = np.array(goal["center"], float)
    target[2] += (goal["span"][2] + obj["span"][2]) / 2 + 0.003
    failure = "无连续可行路径"
    # 平面上未指定最终朝向时，优先选择更直立的放置姿态。
    turns = (0,) if descending else (0, -30, 30, -60, 60, -85, 85)
    level = obj["span"][2] > max(obj["span"][:2]) or rot[2, 0] > -0.6
    candidates = [(0, 0)] if level else [(t, u) for t in (0, 15, 30, 45, 60) for u in turns]
    for tilt, turn in candidates:
        yaw = (initial_yaw + turn + 180) % 360 - 180
        try:
            end = target - rot @ off
            for _ in range(3):
                if level:
                    yaw, tilt = level_target(arm, rot, end)
                    turn = (yaw - initial_yaw + 180) % 360 - 180
                r = arm.frame([*end, yaw], tilt)
                end = target - r @ off
            if not arm.in_workspace(end) or arm.inverse(end, r, state[side][:-1]) is None:
                continue
            hover = end.copy()
            hover[2] = max(tcp[2], end[2] + 0.065)
            path = []
            current = state
            for xyz in [end] if descending else [hover, end]:
                targets = {s: [] for s in state}
                targets[side] = [*xyz, yaw, float(state[side][-1]), tilt]
                segment = control.plan(targets, initial=current)
                path.extend(segment)
                current = dict(zip(state, np.split(segment[-1], len(state))))
            final_pos, final_rot = arm.fk(current[side][:-1])
            if level and (final_rot @ rot.T)[2, 2] < 0.98:
                continue
            if np.linalg.norm(final_pos + final_rot @ off - target) > 0.005:
                continue
            release = {s: q.copy() for s, q in current.items()}
            release[side][-1] = 1
            # 给夹爪留出完全打开的时间，再沿接近轴反向撤离，避免斜指横推物体。
            retreat = []
            q = release[side][:-1].copy()
            for distance in np.linspace(0.012, 0.072, 6):
                delta = -final_rot[:, 0]
                if delta[2] <= 0:
                    delta = np.array([0.0, 0.0, 1.0])
                xyz = final_pos + distance * delta
                if not arm.in_workspace(xyz):
                    break
                q = arm.inverse(xyz, final_rot, q)
                if (
                    q is None
                    or not np.isfinite(q).all()
                    or np.linalg.norm(arm.fk(q)[1] - final_rot) > 0.05
                ):
                    break
                retracted = {s: v.copy() for s, v in release.items()}
                retracted[side][:-1] = q
                retreat.append(np.concatenate(list(retracted.values())))
            if len(retreat) < 3:
                failure = "撤离路径不足"
                continue
            opened = np.concatenate(list(release.values()))
            return path + [opened.copy() for _ in range(3)] + retreat, dict(
                observe_after=len(path),
                hover_after=len(path) - len(segment),
                settle_steps=3,
                withdrawal_steps=len(retreat),
                offset_tool=off.round(4).tolist(),
                planned_center=target.round(4).tolist(),
                planned_tcp=final_pos.round(4).tolist(),
                tilt=tilt,
                yaw_change=turn,
            )
        except ValueError as exc:
            failure = str(exc)
    raise ValueError(failure)
