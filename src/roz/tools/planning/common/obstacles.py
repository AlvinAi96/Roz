"""先按占用体素筛选，再用带观测误差的点与独立机器人碰撞体检查距离。"""

from itertools import product

from roz.envs.robot_kinematics import compile_distance_probe


class ObservedCollisionWorld:
    def __init__(self, hardware, scene, voxel_size=0.025, max_cells=12000):
        import mujoco
        import numpy as np
        from scipy.spatial import cKDTree

        if (
            isinstance(voxel_size, bool)
            or not isinstance(voxel_size, (int, float))
            or not np.isfinite(voxel_size)
            or not 0.001 <= voxel_size <= 0.1
        ):
            raise ValueError("initial occupied-cell size must be .001..0.1 metres")
        if type(max_cells) is not int or not 8 <= max_cells <= 20000:
            raise ValueError("occupied-cell cap must be 8..20000")
        self.held = None
        self.contact_region = None
        self.hardware = hardware
        self.np = np
        self.mj = mujoco
        self.voxel_size = float(voxel_size)
        points = scene.points
        self.points = points
        self.uncertainty = scene.uncertainty
        if len(points):
            while True:
                cells, inverse = np.unique(
                    np.floor(points / self.voxel_size).astype("int64"), axis=0, return_inverse=True
                )
                if len(cells) <= max_cells:
                    break
                self.voxel_size *= 1.5
            uncertainty = np.zeros(len(cells))
            np.maximum.at(uncertainty, inverse, scene.uncertainty)
            inverse = inverse.reshape(-1)
            self.order = np.argsort(inverse)
            self.offsets = np.r_[0, np.cumsum(np.bincount(inverse))]
            self.centers = (cells + 0.5) * self.voxel_size
            self.half_sizes = self.voxel_size / 2 + uncertainty
        else:
            self.centers = np.empty((0, 3))
            self.half_sizes = np.empty(0)
        self.center_index = cKDTree(self.centers)
        self.max_half_size = float(self.half_sizes.max(initial=0))
        # 每个体素都编译成碰撞体会放大孤立像素，也会在每次观测后重新编译整个模型。
        # 此处复用一个只含机器人和微小球形测距探针的模型。
        self.model = compile_distance_probe(hardware.source_xml)
        self.data = mujoco.MjData(self.model)
        self.probe = self.model.geom("roz_sensor_distance_probe").id
        self.geoms = [
            i
            for i in range(self.model.ngeom)
            if i != self.probe and (self.model.geom_contype[i] or self.model.geom_conaffinity[i])
        ]
        # 用机械臂碰撞网格的支撑平面排除包围盒角部的远点。
        # 每个平面都包住完整碰撞网格，近点仍由原生 MuJoCo 计算实际距离。
        axes = np.array(
            [
                direction
                for direction in product((-1, 0, 1), repeat=3)
                if sum(value != 0 for value in direction) >= 2
            ],
            dtype=float,
        )
        self.support_axes = axes / np.linalg.norm(axes, axis=1, keepdims=True)
        self.mesh_support = {}
        for gid in self.geoms:
            if self.model.geom_type[gid] == mujoco.mjtGeom.mjGEOM_MESH:
                mesh = int(self.model.geom_dataid[gid])
                start = self.model.mesh_vertadr[mesh]
                end = start + self.model.mesh_vertnum[mesh]
                vertices = self.model.mesh_vert[start:end]
                local_center = self.model.geom_aabb[gid, :3]
                self.mesh_support[gid] = ((vertices - local_center) @ self.support_axes.T).max(
                    axis=0
                )
        self.scope = "whole moving robot CAD vs uncertainty-inflated RGB-D samples in observed occupied cells; unseen space and hidden payload UNKNOWN"

    def nearby(self, gid, carried_points):
        """包围盒只用于排除不相交的体素。保留所有有机会接触的样本。"""
        np = self.np
        center = self.data.geom_xpos[gid]
        rotation = self.data.geom_xmat[gid].reshape(3, 3)
        origin = self.model.geom_aabb[gid, :3]
        half = self.model.geom_aabb[gid, 3:]
        world_center = center + rotation @ origin
        extent = np.abs(rotation) @ half
        near = self.intersecting_cells(world_center, extent)
        if len(near):
            ids = np.concatenate([self.order[self.offsets[i] : self.offsets[i + 1]] for i in near])
            if self.held is not None:
                ids = ids[~self.held.carried[ids]]
            yield from self.in_box(ids, self.points[ids], world_center, rotation, half, gid)

        if carried_points is not None and not self.model.geom(gid).name.startswith(
            "gripper0_finger"
        ):
            # 只允许指腹夹持。即使该连杆附近没有静态体素，也要检查随动点与掌心及臂的距离。
            yield from self.in_box(
                self.held.indices, carried_points, world_center, rotation, half, gid
            )

    def intersecting_cells(self, center, extent):
        """先取能完整包住查询盒的球，再逐轴复核体素，保留原检查顺序。"""
        np = self.np
        radius = float(np.linalg.norm(extent + self.max_half_size)) + 1e-12
        indices = np.asarray(
            self.center_index.query_ball_point(center, radius, return_sorted=True), dtype=int
        )
        valid = (
            np.abs(self.centers[indices] - center) <= extent + self.half_sizes[indices, None]
        ).all(axis=1)
        return indices[valid]

    def in_box(self, ids, points, center, rotation, half, gid):
        """保留原始点的索引和不确定度，用候选位姿下的新坐标精查。"""
        np = self.np
        relative = (points - center) @ rotation
        margin = self.uncertainty[ids] + 1e-5
        candidates = np.flatnonzero((np.abs(relative) <= half + margin[:, None]).all(axis=1))
        if gid in self.mesh_support and len(candidates):
            distances = relative[candidates] @ self.support_axes.T - self.mesh_support[gid]
            # 原生距离包含探针半径。额外 10 微米覆盖矩阵计算误差。
            tolerance = margin[candidates] + self.model.geom_size[self.probe, 0]
            candidates = candidates[np.all(distances <= tolerance[:, None], axis=1)]
        for i in candidates:
            yield ids[i], points[i]

    def collisions(self, joints):
        """仅当传感器误差范围内的点与机械臂相交时，才把该体素报告为障碍。"""
        if not len(self.points):
            return []
        h = self.hardware
        h._set(joints)
        self.data.qpos[:] = h.data.qpos
        self.mj.mj_forward(self.model, self.data)
        contacts = []
        carried_points = self.held.transformed() if self.held is not None else None
        for gid in self.geoms:
            for index, point in self.nearby(gid, carried_points):
                self.data.geom_xpos[self.probe] = point
                margin = float(self.uncertainty[index])
                distance = self.mj.mj_geomDistance(
                    self.model, self.data, self.probe, gid, margin + 0.00002, None
                )
                if distance <= margin:
                    from roz.tools.planning.single.approach import finger_contact

                    if finger_contact(self, gid, index, distance):
                        continue
                    contacts.append(
                        dict(
                            source="指间随动点"
                            if self.held is not None and self.held.carried[index]
                            else "RGB-D 占用体素内实测点",
                            robot_geom=self.model.geom(gid).name,
                            point_world=point.tolist(),
                            uncertainty_m=margin,
                            penetration_m=margin - float(distance),
                        )
                    )
                    break
        return contacts
