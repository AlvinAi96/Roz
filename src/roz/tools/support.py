"""从测得的桌面拟合高度。只在有广泛水平支撑证据的工作区检查实际机械臂外形。"""


def support_height(points):
    """以 4 毫米高度带找水平支撑面，排除仅在小物体上集中的深度点。"""
    import numpy as np

    if len(points) < 256:
        return None
    z = points[:, 2]
    bins, count = np.unique(np.rint(z / 0.004), return_counts=True)
    for index in np.argsort(-count)[:5]:
        if count[index] < max(256, 0.1 * len(points)):
            break
        surface = points[np.abs(z - bins[index] * 0.004) <= 0.003]
        # 在水平面划分 5 厘米方格。细长物体或狭小平面不能作为桌面。
        cells = np.unique(np.floor(surface[:, :2] / 0.05), axis=0)
        if len(cells) < 36 or np.linalg.eigvalsh(np.cov(cells.T))[0] < 2:
            continue
        level = float(np.median(surface[:, 2]))
        return dict(
            height_m=level,
            points=len(surface),
            cells=len(cells),
            residual_m=float(np.quantile(np.abs(surface[:, 2] - level), 0.95)),
        )
    return None


def below_support(world, support):
    """关节已更新到待查姿态。先用包围盒过滤，临近桌面时复核碰撞网格顶点。"""
    import numpy as np

    mj, model, data = world.mj, world.model, world.data
    threshold = support["height_m"] + support["residual_m"] + 0.002
    for gid in world.geoms:
        if model.body_weldid[model.geom_bodyid[gid]] == 0:
            continue
        axis = data.geom_xmat[gid].reshape(3, 3)[2]
        z = data.geom_xpos[gid, 2]
        box = model.geom_aabb[gid]
        low = z + axis @ box[:3] - np.abs(axis) @ box[3:]
        if low >= threshold:
            continue
        if model.geom_type[gid] == mj.mjtGeom.mjGEOM_MESH:
            mesh = model.geom_dataid[gid]
            start = model.mesh_vertadr[mesh]
            vertices = model.mesh_vert[start : start + model.mesh_vertnum[mesh]]
            low = z + np.min(vertices @ axis)
        if low < threshold:
            return [
                dict(
                    source="观测支撑面",
                    robot_geom=model.geom(gid).name,
                    minimum_z_m=float(low),
                    required_z_m=threshold,
                )
            ]
    return []
