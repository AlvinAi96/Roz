"""根据标定和深度检查已测区域。机械臂外形来自独立模型，遮挡和未观测区域保持未知。"""

import math

from roz.contracts import finite_vector


class SensorScene:
    def __init__(self, captures, proxy_radius=0.015, hardware=None):
        import numpy as np

        from roz.tools.perception.common.perception import unproject, validate_calibration

        if (
            not isinstance(proxy_radius, (int, float))
            or not math.isfinite(proxy_radius)
            or not 0.003 <= proxy_radius <= 0.15
        ):
            raise ValueError("TCP proxy radius must be in .003..15 metres")
        self.radius = float(proxy_radius)
        self.views = []
        clouds = []
        self.camera_slices = []
        start = 0
        uncertainties = []
        filtered_frames = {}
        self.self_surface_points_removed = 0
        for capture in captures:
            depth = capture["depth"]
            if depth is None:
                continue
            metadata = capture["metadata"]
            k, rotation, position = validate_calibration(metadata["calibration"], depth.shape)
            noise = metadata.get("depth_noise", {})
            depth_error = (
                0.006
                + 3 * float(noise.get("sigma_m", 0))
                + float(noise.get("quantization_m", 0)) / 2
            )
            key = (
                metadata.get("calibration_sha256"),
                metadata.get("sha256", {}).get("depth_m.npy"),
                depth_error,
            )
            reusable = bool(key[0] and key[1])
            prior = filtered_frames.get(key) if reusable else None
            if prior is not None and np.array_equal(prior[0], depth, equal_nan=True):
                # 同姿态下的重复取图保留独立证据编号，共用已计算的占用样本。
                _, points, footprint, removed = prior
            else:
                valid = np.isfinite(depth) & (depth > 0) & (depth < 10)
                points, _ = unproject(depth, valid, metadata["calibration"])
                alignment = depth[valid] * math.sqrt(2) / 2 / min(k[0, 0], k[1, 1]) + 0.006
                footprint = alignment + depth_error - 0.006
                removed = 0
                if hardware is not None and callable(getattr(hardware, "visible_self_mask", None)):
                    own = hardware.visible_self_mask(
                        points, position, tolerance=alignment, pixel_grid=(valid, k, rotation)
                    )
                    removed = int(own.sum())
                    points = points[~own]
                    footprint = footprint[~own]
                if reusable:
                    filtered_frames[key] = depth, points, footprint, removed
            self.self_surface_points_removed += removed
            clouds.append(points)
            self.camera_slices.append((metadata.get("camera"), slice(start, start + len(points))))
            start += len(points)
            uncertainties.append(footprint)
            self.views.append((depth, k, rotation, position, metadata["capture_id"], depth_error))
        self.points = np.concatenate(clouds) if clouds else np.empty((0, 3))
        self.uncertainty = np.concatenate(uncertainties) if uncertainties else np.empty(0)
        self.scope = (
            "sampled TCP proxy + robot self-contact; arm/payload environment clearance NOT_CHECKED"
        )
        # 在球心与球面取样。立方体角点距中心为半径的 √3 倍，不属于球形代理。
        directions = np.array(
            [[a, b, c] for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
        )
        self.offsets = (
            directions
            * self.radius
            / np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1)
        )

    def sphere(self, center):
        import numpy as np

        center = np.array(finite_vector(list(center), 3))
        if not self.views:
            return {"status": "UNKNOWN", "reason": "no current calibrated RGB-D evidence"}
        if len(self.points):
            # Spatial broad phase before computing exact point-to-proxy distance.
            broad = self.radius + float(self.uncertainty.max())
            ids = np.nonzero(np.all(np.abs(self.points - center) <= broad, axis=1))[0]
            if len(ids) and np.any(
                np.linalg.norm(self.points[ids] - center, axis=1)
                <= self.radius + self.uncertainty[ids]
            ):
                return {
                    "status": "FAIL",
                    "reason": "pixel-footprint/depth-error inflated observed surface intersects TCP proxy",
                }
        samples = center + self.offsets
        known = np.zeros(len(samples), dtype=bool)
        for depth, k, rotation, position, _, depth_error in self.views:
            camera = (samples - position) @ rotation
            axial = -camera[:, 2]
            safe = np.where(axial > 1e-8, axial, 1.0)
            x = np.floor(k[0, 0] * camera[:, 0] / safe + k[0, 2]).astype(int)
            y = np.floor(-k[1, 1] * camera[:, 1] / safe + k[1, 2]).astype(int)
            visible = (
                (axial > 0) & (x >= 0) & (x < depth.shape[1]) & (y >= 0) & (y < depth.shape[0])
            )
            ids = np.nonzero(visible)[0]
            measured = depth[y[ids], x[ids]]
            free = np.isfinite(measured) & (measured > 0) & (axial[ids] < measured - depth_error)
            known[ids[free]] = True
        return {
            "status": "PASS" if known.all() else "UNKNOWN",
            "reason": "proxy samples lie in observed free rays"
            if known.all()
            else "proxy includes unseen/occluded space",
            "known_samples": int(known.sum()),
            "samples": len(known),
            "proxy_radius_m": self.radius,
            "scope": self.scope,
        }


def current_captures(runtime):
    """按本次场景版本收集最多八帧标定观测。"""
    return [
        c
        for c in runtime.sensing.captures.values()
        if c["metadata"]["scene_revision"] == runtime.scene_revision
        and c["metadata"]["branch"] == runtime.branch
    ][-8:]


def current_scene(runtime, radius=0.015, hardware=None):
    return SensorScene(current_captures(runtime), radius, hardware)


class SensorJointModel:
    """Conservative sampled TCP evidence layered on robot-only kinematics."""

    def __init__(self, hardware, scene, *, use_support=False):
        self.use_support = use_support
        self.support = None
        self.hardware, self.scene = hardware, scene
        self.current_q = hardware.current_q
        self.limits = hardware.limits
        self.payload = None
        self.support_release = None
        self.unknown_encountered = False
        self.world = None
        self.check_collisions = scene is not None
        if scene is not None and hasattr(hardware, "source_xml"):
            from roz.tools.planning.common.obstacles import ObservedCollisionWorld

            self.world = ObservedCollisionWorld(hardware, scene)
            scene.scope = self.world.scope + "; TCP free-ray samples additionally checked"

            if use_support:
                from roz.functions.geometry.support import support_height

                self.support = support_height(scene.points)
                scene.scope = (
                    self.world.scope
                    + "；按真实手指和手掌外形检查桌面，指间空间不视为实体，遮挡区未知"
                )

    def evaluate(self, joints):
        return self.hardware.evaluate(joints)

    def planning_copy(self, hardware):
        """只共享只读点云、体素索引和支撑面。候选的接触状态与仿真数据单独分配。"""
        from copy import copy

        model = copy(self)
        model.hardware = hardware
        model.current_q = hardware.current_q
        model.limits = hardware.limits
        model.unknown_encountered = False
        if self.world is not None:
            model.world = copy(self.world)
            model.world.hardware = hardware
            model.world.data = self.world.mj.MjData(self.world.model)
            model.world.held = None
            model.world.contact_region = None
            model.world.contact_points = None
        return model

    def collisions(self, joints):
        if not self.check_collisions:
            return []
        contacts = self.hardware.collisions(joints)
        if contacts:
            return contacts
        if self.world is not None:
            contacts = self.world.collisions(joints)
            if contacts:
                return contacts
        if self.use_support:
            from roz.functions.geometry.support import below_support

            if self.support is None or self.world is None:
                return [
                    dict(source="观测支撑面", status="UNKNOWN", reason="当前图像无法确定水平支撑面")
                ]
            table = below_support(self.world, self.support)
            if table or self.world.held is None:
                return table
            return self.world.held.collisions()
        position, _, _ = self.hardware.evaluate(joints)
        check = self.scene.sphere(position.tolist())
        self.unknown_encountered |= check["status"] == "UNKNOWN"
        return (
            []
            if check["status"] == "PASS"
            else [
                {"source": "RGB-D TCP proxy", "status": check["status"], "reason": check["reason"]}
            ]
        )
