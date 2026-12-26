"""闭爪前筛选可见的试抬和短撤方向，执行时仍以当前观测规划。"""


def preview(runtime, model, region, grasp):
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.perception.common.measurement import read_points

    hardware = model.hardware
    item = runtime.measurements.for_planning(region["candidate_id"])
    surface = read_points(runtime, item)
    if len(surface) < 64:
        return {"status": "UNKNOWN", "reason": "试抬预检缺少可见目标表面"}
    base = hardware.data.xmat[1].reshape(3, 3)
    surface = surface @ base.T + hardware.data.xpos[1]
    lo, hi = np.quantile(surface, [0.01, 0.99], axis=0)
    nearby = model.world.points
    nearby = nearby[
        np.all((nearby >= lo - (0.052, 0.052, 0)) & (nearby <= hi + (0.052, 0.052, 0.070)), axis=1)
    ]
    if len(nearby):
        nearby = nearby[cKDTree(surface).query(nearby)[0] > 0.006]
    if not len(nearby):
        return {"status": "PASS", "reason": "试抬附近无额外实测点"}

    from roz.functions.kinematics.pose_ik import world_target

    origin, rotation, _ = world_target(hardware, grasp)
    if np.linalg.norm(rotation[:, 0][:2]) < 0.9:
        return {"status": "UNKNOWN", "reason": "当前视角不能约束短撤方向"}
    axis = rotation[:, 0].copy()
    axis[2] = 0
    axis /= np.linalg.norm(axis)
    # 把可见物体和指间附近的夹爪范围一起纳入粗筛。这里只用于候选排序。
    lower = np.minimum(lo, origin - np.abs(axis) * 0.042)
    upper = np.maximum(hi, origin + np.abs(axis) * 0.042)

    def overlaps(shift):
        return bool(
            np.any(
                np.all(
                    (nearby >= lower + shift - 0.004) & (nearby <= upper + shift + 0.004), axis=1
                )
            )
        )

    for height in (0.015, 0.03, 0.045, 0.06):
        if overlaps((0, 0, height)):
            return {"status": "UNKNOWN", "reason": "试抬附近的实测点占用保守外框"}
    directions = (axis, -axis, np.cross([0, 0, 1], axis), np.cross(axis, [0, 0, 1]))
    lift = np.array([0, 0, 0.06])
    count = sum(
        not any(overlaps(lift + direction * distance) for distance in (0.015, 0.03))
        for direction in directions
    )
    return {
        "status": "PASS" if count else "UNKNOWN",
        "reason": "按可见外框估计的试抬与短撤方向",
        "visible_clear_directions": count,
    }
