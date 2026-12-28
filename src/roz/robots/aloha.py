"""从 Aloha URDF 计算平行夹爪的双臂路点，不依赖场景物体。"""

import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def vector(element, key):
    return np.fromstring(element.get(key, "0 0 0"), sep=" ")


def _collision_mesh(urdf, root, link):
    """AgileX 的碰撞网格以米为单位，坐标系与连杆一致。更换装配时先核对这两项。"""
    collision = root.find(f"./link[@name='{link}']/collision")
    if collision is None:
        raise ValueError("缺少 Aloha 连杆碰撞体")
    origin = collision.find("origin")
    mesh = collision.find("geometry/mesh")
    if origin is not None and (vector(origin, "xyz").any() or vector(origin, "rpy").any()):
        raise ValueError("Aloha 碰撞体有未标定的位姿偏移")
    if mesh is None or ("scale" in mesh.attrib and not np.all(vector(mesh, "scale") == 1)):
        raise ValueError("需要原始尺寸的 Aloha 碰撞网格")
    return urdf.parent / mesh.attrib["filename"]


@lru_cache(maxsize=4)
def _hull(path):
    """只读机器人自身的碰撞网格，不创建仿真场景或规划世界。"""
    import trimesh
    from mplib.collision_detection import fcl

    # 以毫米构造凸包，避免清理退化三角形时误删小面。FCL 使用米并验证网格闭合。
    hull = trimesh.load_mesh(path).apply_scale(1000).convex_hull
    return fcl.Convex(np.asarray(hull.vertices) / 1000, np.asarray(hull.faces, dtype=np.int32))


def check_tilt(tilt):
    if not 0 <= tilt <= 120:
        raise ValueError("倾角超出范围")
    if abs(tilt - 90) < 1:
        raise ValueError("水平附近偏航角不稳定，倾角请选 89 度以下或 91 度以上")


def jaw_angles(rotation):
    """由末端姿态计算指间轴与水平面的夹角，以及保持两指等高的偏航角。"""
    # 工具 x 轴沿接近方向，y 轴沿两指开合方向。近乎垂直时水平参考不唯一。
    x, y = rotation[:2, 0]
    if np.hypot(x, y) < np.sin(np.deg2rad(1)):
        return None
    level = np.degrees(np.arctan2(-x, y))
    slope = np.degrees(np.arcsin(np.clip(abs(rotation[2, 1]), 0, 1)))
    # 接近水平时，偏航误差在开合轴的高度方向被放大。
    digits = 3 if abs(rotation[2, 0]) < np.cos(np.deg2rad(75)) else 1
    # 两指对称，交换两指不应改变夹角或建议。
    return {
        "slope_deg": round(float(slope), 1),
        "level_yaw_deg": round(float((level + 90) % 180 - 90), digits),
    }


class AlohaArm:
    """平台专有参数仅放在 Aloha 适配层。"""

    ik_tolerance = 0.001  # 米

    # AgileX 的 link7 相对 TCP 的外包尺寸（米，向外取整）。包含两指全部开合行程。
    fingertip_reach = 0.036
    open_half_gap = 0.04765  # 张开时从中线到指内侧
    open_half_span = 0.060
    finger_half_width = 0.019

    # AgileX link6 的壳体在工具轴 16.5–56 mm 处。只检查内缩后的核心，
    # 不把指间抓取区域算进来。起始手部附近的深度可能来自机器人自身。
    wrist_radius = 0.015
    hand_radius = 0.140

    def wrist_center(self, q):
        position, rotation = self.fk(q)
        return position - (self.bias - 0.036) * rotation[:, 0]

    @staticmethod
    def in_workspace(point):
        # 场景高度不参与筛选。可达性由后续 URDF 逆解和关节限位决定。
        return np.shape(point) == (3,) and np.isfinite(point).all()

    def __init__(self, robot, side):
        pose = getattr(robot, side + "_entity_origion_pose")
        self.origin = pose.to_transformation_matrix().astype(float)
        urdf = Path(getattr(robot, side + "_urdf_path")).resolve()
        root = ET.parse(urdf)
        joints = {j.find("child").get("link"): j for j in root.findall("joint")}
        name = getattr(robot, side + "_move_group")
        links = []
        self.chain = []
        bounds = []
        while name in joints:
            links.insert(0, name)
            j = joints[name]
            origin = j.find("origin")
            axis = None if j.get("type") == "fixed" else vector(j.find("axis"), "xyz")
            if axis is not None:
                limit = j.find("limit")
                bounds.insert(0, [float(limit.get(k)) for k in ("lower", "upper")])
            self.chain.insert(
                0,
                (
                    vector(origin, "xyz"),
                    Rotation.from_euler("xyz", vector(origin, "rpy")).as_matrix(),
                    axis,
                ),
            )
            name = j.find("parent").get("link")
        self.lower, self.upper = np.asarray(bounds).T
        self.bias = getattr(robot, side + "_gripper_bias")
        # 固定基座关节后为六个转动关节。link3 到 link5 之间是第四、第五轴。
        self.wrist_meshes = tuple(
            _collision_mesh(urdf, root, link) for link in (links[-4], links[-2])
        )

    def wrist_overlap(self, q):
        """只检查后折时前臂和腕部外壳的凸包。忽略逆解容差内的浅重叠。"""
        if np.cos(q[3]) >= 0:
            return False
        from mplib import Pose
        from mplib.collision_detection import fcl

        # 两个零件的相对姿态只取决于第四、第五轴。
        p, r = np.zeros(3), np.eye(3)
        for (xyz, rot, axis), angle in zip(self.chain[-3:-1], q[3:5]):
            p = p + r @ xyz
            r = r @ rot @ Rotation.from_rotvec(axis * angle).as_matrix()
        base, wrist = map(_hull, self.wrist_meshes)
        pose = Pose(p, Rotation.from_matrix(r).as_quat()[[3, 0, 1, 2]])
        result = fcl.collide(
            fcl.CollisionObject(base),
            fcl.CollisionObject(wrist, pose),
            fcl.CollisionRequest(enable_contact=True),
        )
        return any(c.penetration_depth > self.ik_tolerance for c in result.get_contacts())

    def fk(self, q):
        p, r = self.origin[:3, 3], self.origin[:3, :3]
        angles = iter(q)
        for xyz, rot, axis in self.chain:
            p, r = p + r @ xyz, r @ rot
            if axis is not None:
                r = r @ Rotation.from_rotvec(axis * next(angles)).as_matrix()
        return p + self.bias * r[:, 0], r

    def frame(self, target, tilt):
        """绕基座到目标的水平径向倾斜。夹爪开合轴在水平面上的投影保持指定方位。"""
        check_tilt(tilt)
        x, y, _, yaw = target
        base = self.origin[:3, 3] + self.origin[:3, :3] @ self.chain[0][0]
        radial = np.array([x, y]) - base[:2]
        reach = np.linalg.norm(radial)
        if tilt and reach < 1e-9:
            raise ValueError("目标在基座正上方，无法确定倾斜方向")
        radial /= max(1e-9, reach)
        a = np.deg2rad(yaw)
        t = np.deg2rad(tilt)
        axis = np.r_[np.tan(t) * radial, -1.0]
        axis /= np.linalg.norm(axis)
        if tilt > 90:
            # 正切在 90° 后反号。指尖仍然朝外，此时应朝上。
            axis = -axis
        finger = np.array([np.cos(a), np.sin(a), 0.0])
        finger[2] = -np.dot(finger, axis) / axis[2]
        finger /= np.linalg.norm(finger)
        return np.column_stack((axis, finger, np.cross(axis, finger)))

    def inverse(self, xyz, goal, current):
        """解指定姿态。两指对称，允许绕工具轴半转，选关节变化小的解。"""

        def residual(q):
            p, r = self.fk(q)
            return np.r_[p - xyz, self.bias * Rotation.from_matrix(r.T @ goal).as_rotvec()]

        # Aloha 的第五轴折回近半圈时可能产生很大的跟踪偏差。
        # 这是平台运动范围的保守限制，不根据任务或目标物体切换。
        lo, hi = self.lower.copy(), self.upper.copy()
        lo[4], hi[4] = max(lo[4], -np.pi / 2), min(hi[4], np.pi / 2)
        candidates = []
        for seed in (current, np.array([0.0, 1.6, 1.6, -1.0, 0.0, 0.0])):
            sol = least_squares(residual, np.clip(seed, lo, hi), bounds=(lo, hi), max_nfev=40)
            if np.linalg.norm(sol.fun) > self.ik_tolerance:
                continue
            for flip in (0.0, np.pi):
                q = sol.x.copy()
                q[-1] += flip
                q = current + (q - current + np.pi) % (2 * np.pi) - np.pi
                if np.all((lo <= q) & (q <= hi)):
                    candidates.append(q)
            if candidates:
                best = min(candidates, key=lambda q: np.linalg.norm(q - current))
                # 两指互换仅改变第六轴，不会消除腕部后折。
                return None if self.wrist_overlap(best) else best
        return None

    def solve(self, target, current, tilt=None):
        """自动模式先试竖直，再逐级放宽倾角。显式指定的角度不自动修改。"""
        for angle in (0, 15, 30, 45, 60) if tilt is None else (tilt,):
            goal = self.frame(target, angle)
            q = self.inverse(np.asarray(target[:3]), goal, current)
            if q is not None:
                return q
        raise ValueError("当前位置和姿态不可达，请调整目标或倾角")
