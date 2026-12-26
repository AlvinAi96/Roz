"""只根据机械臂规格和编码器建立独立的正逆运动学及自碰撞模型。"""

import hashlib
import xml.etree.ElementTree as ET
from functools import lru_cache


@lru_cache(maxsize=12)
def compile_hardware(xml):
    import mujoco

    root = ET.fromstring(xml)
    if root.find("compiler") is None or root.find("compiler").get("angle") != "radian":
        raise ValueError("hardware exporter must explicitly declare radians")
    bodies = root.find("worldbody").findall("body")
    if len(bodies) != 1 or not bodies[0].get("name", "").startswith("robot"):
        raise ValueError("hardware description must contain exactly one declared robot root")
    if root.findall(".//freejoint") or any(
        j.get("type") == "free" for j in root.findall(".//joint")
    ):
        raise ValueError("floating scene/object joints are not permitted in hardware model")
    return mujoco.MjModel.from_xml_string(xml)


@lru_cache(maxsize=12)
def compile_distance_probe(xml):
    import mujoco

    root = ET.fromstring(xml)
    ET.SubElement(
        root.find("worldbody"),
        "geom",
        {
            "name": "roz_sensor_distance_probe",
            "type": "sphere",
            "size": ".00001",
            "pos": "0 0 0",
            "contype": "0",
            "conaffinity": "0",
            "group": "5",
            "rgba": "0 0 0 0",
        },
    )
    return mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))


class RobotKinematics:
    def __init__(self, description):
        import mujoco
        import numpy as np

        self.np, self.mj = np, mujoco
        xml = description["xml"]
        self.source_xml = xml
        self.hardware_sha256 = hashlib.sha256(xml.encode()).hexdigest()
        self.model = compile_hardware(xml)
        self.data = mujoco.MjData(self.model)
        names = description["arm_joints"]
        encoders = description["joint_positions"]
        if set(encoders) != {
            mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_JOINT, j)
            for j in range(self.model.njnt)
        }:
            raise ValueError(
                "every hardware joint requires an encoder reading, and no scene joints are allowed"
            )
        self.encoder_indices = {}
        for name in encoders:
            j = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name)
            if self.model.jnt_type[j] not in (
                mujoco.mjtJoint.mjJNT_HINGE,
                mujoco.mjtJoint.mjJNT_SLIDE,
            ):
                raise ValueError("only scalar hardware joints supported")
            self.encoder_indices[name] = self.model.jnt_qposadr[j]
        jids = np.array(
            [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n) for n in names]
        )
        if (jids < 0).any():
            raise ValueError("arm joint missing from hardware description")
        self.q_indices = self.model.jnt_qposadr[jids].copy()
        self.read_encoders(encoders)
        self.v_indices = self.model.jnt_dofadr[jids].copy()
        self.current_q = self.data.qpos[self.q_indices].copy()
        self.limits = self.model.jnt_range[jids].copy()
        self.site = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, description["eef_site"])
        if self.site < 0:
            raise ValueError("eef site absent from hardware model")
        self.payload = None
        self.support_release = None
        self.geometry_access = (
            "declared robot-only hardware + encoder readings; no scene geometry or grasp oracle"
        )
        self._set(self.current_q)

    def read_encoders(self, encoders):
        """保持同一硬件标定，只更新本次实测的全部关节位置。"""
        if set(encoders) != self.encoder_indices.keys():
            raise ValueError("encoder readings do not match the current hardware")
        values = self.np.asarray([encoders[name] for name in self.encoder_indices], dtype=float)
        if not self.np.isfinite(values).all():
            raise ValueError("nonfinite encoder")
        self.data.qpos[list(self.encoder_indices.values())] = values
        self.current_q = self.data.qpos[self.q_indices].copy()

    def _set(self, joints):
        q = self.np.asarray(joints, dtype=float)
        if q.shape != self.current_q.shape or not self.np.isfinite(q).all():
            raise ValueError("finite matching joint vector required")
        self.data.qpos[self.q_indices] = q
        self.mj.mj_forward(self.model, self.data)

    def evaluate(self, joints):
        self._set(joints)
        np, mj = self.np, self.mj
        jp, jr = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))
        mj.mj_jacSite(self.model, self.data, jp, jr, self.site)
        return (
            self.data.site_xpos[self.site].copy(),
            self.data.site_xmat[self.site].reshape(3, 3).copy(),
            np.vstack((jp[:, self.v_indices], jr[:, self.v_indices])),
        )

    def collisions(self, joints):
        self._set(joints)
        return [
            {
                "geoms": [
                    self.mj.mj_id2name(self.model, self.mj.mjtObj.mjOBJ_GEOM, int(i))
                    for i in (c.geom1, c.geom2)
                ],
                "penetration_m": -float(c.dist),
                "scope": "robot self-contact only",
            }
            for c in self.data.contact[: self.data.ncon]
            if c.dist < -1e-5
        ][:20]

    def visible_self_mask(self, points, camera_position, tolerance=0.003, *, pixel_grid=None):
        """Match observed depth to the declared robot mesh, without scene labels."""
        np, mj = self.np, self.mj
        self._set(self.current_q)
        position = np.asarray(camera_position, dtype=float)
        vectors = np.asarray(points, dtype=float) - position
        distances = np.linalg.norm(vectors, axis=1)
        directions = vectors / np.maximum(distances[:, None], 1e-12)
        geometry = np.full(len(points), -1, dtype=np.int32)
        hits = np.full(len(points), -1.0, dtype=float)
        tol = np.broadcast_to(np.asarray(tolerance), distances.shape)
        visual = np.flatnonzero(self.model.geom_group == 1)
        padded_visual = np.ones(len(points), dtype=bool)
        candidates = np.arange(len(points))
        if (
            len(visual)
            and not np.isin(
                self.model.geom_type[visual], (mj.mjtGeom.mjGEOM_PLANE, mj.mjtGeom.mjGEOM_HFIELD)
            ).any()
        ):
            rotation = self.data.geom_xmat[visual].reshape(-1, 3, 3)
            local_center, local_extent = np.split(self.model.geom_aabb[visual], 2, axis=1)
            centers = self.data.geom_xpos[visual] + (rotation @ local_center[..., None])[..., 0]
            extents = (np.abs(rotation) @ local_extent[..., None])[..., 0]
            lower, upper = (centers - extents).min(axis=0), (centers + extents).max(axis=0)
            # 只有可能在观测距离误差内命中外形的点才需发射光线。
            gap = np.maximum(lower - points, points - upper).max(axis=1)
            candidates = np.flatnonzero(gap <= tol + 1e-7)
            if pixel_grid is not None:
                _, k, _ = pixel_grid
                pixel_slack = distances * np.hypot(0.5 / k[0, 0], 0.5 / k[1, 1])
                padded_visual = gap <= tol + pixel_slack + 1e-7
        own = np.zeros(len(points), dtype=bool)
        # Robosuite 相机渲染第 1 组。碰撞代理须留给下面的独立检查。
        visual_groups = np.array([0, 1, 0, 0, 0, 0], dtype=np.uint8)
        if len(candidates):
            count = len(candidates)
            mj.mj_multiRay(
                self.model,
                self.data,
                position,
                directions[candidates].ravel(),
                visual_groups,
                1,
                -1,
                geometry[:count],
                hits[:count],
                count,
                10.0,
            )
            own[candidates] = (hits[:count] > 0) & (
                np.abs(hits[:count] - distances[candidates]) < tol[candidates]
            )
        # 多重采样渲染的轮廓深度可能来自像素边缘。只复核已命中机械臂的相邻像素，
        # 每次仍须在该像素内部命中机械臂可见网格，并与传感器深度一致。
        if pixel_grid is not None and own.any():
            valid, k, rotation = pixel_grid
            matched = np.zeros_like(valid)
            matched[valid] = own
            padded = np.pad(matched, 1)
            neighbors = np.logical_or.reduce(
                [
                    padded[i : i + valid.shape[0], j : j + valid.shape[1]]
                    for i in range(3)
                    for j in range(3)
                ]
            )
            indices = np.flatnonzero(neighbors[valid] & ~own & padded_visual)
            # 像素中心和边界都可能避开细长斜面，补查距中心 1/8、3/8 像素的位置。
            offsets = [(x / 8, y / 8) for x in (-3, -1, 1, 3) for y in (-3, -1, 1, 3)]
            offsets.extend((x / 2, y / 2) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y)
            for x, y in offsets:
                if not len(indices):
                    break
                axial = -(vectors[indices] @ rotation[:, 2])
                offset = x * rotation[:, 0] / k[0, 0] + y * rotation[:, 1] / k[1, 1]
                rays = vectors[indices] + axial[:, None] * offset
                length = np.linalg.norm(rays, axis=1)
                rays /= np.maximum(length[:, None], 1e-12)
                mj.mj_multiRay(
                    self.model,
                    self.data,
                    position,
                    rays.ravel(),
                    visual_groups,
                    1,
                    -1,
                    geometry[: len(indices)],
                    hits[: len(indices)],
                    len(indices),
                    10.0,
                )
                measured = hits[: len(indices)]
                own[indices] = (measured > 0) & (np.abs(measured - length) < tol[indices])
                indices = indices[~own[indices]]
        # 额外剔除落在机械臂已占用碰撞体内部的点。遮挡区域仍保持未知。
        query = compile_distance_probe(self.source_xml)
        data = mj.MjData(query)
        data.qpos[:] = self.data.qpos
        mj.mj_forward(query, data)
        probe = mj.mj_name2id(query, mj.mjtObj.mjOBJ_GEOM, "roz_sensor_distance_probe")
        remaining = np.nonzero(~own)[0]
        for gid in range(query.ngeom):
            if (
                query.geom_group[gid] != 0
                or gid == probe
                or not (query.geom_contype[gid] or query.geom_conaffinity[gid])
            ):
                continue
            broad = query.geom_rbound[gid] + tol[remaining]
            candidates = remaining[
                np.linalg.norm(points[remaining] - data.geom_xpos[gid], axis=1) <= broad
            ]
            for index in candidates:
                data.geom_xpos[probe] = points[index]
                distance = mj.mj_geomDistance(
                    query, data, probe, gid, float(tol[index] + 0.00002), None
                )
                if distance < tol[index]:
                    own[index] = True
            remaining = remaining[~own[remaining]]
            if not len(remaining):
                break
        return own
