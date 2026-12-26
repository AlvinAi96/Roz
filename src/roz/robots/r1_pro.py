"""R1 Pro 的轮式底盘、联动夹爪与固定相机安装位姿。"""

import numpy as np

from roz.functions.kinematics.hardware_fk import from_pose


def gripper_tip():
    return from_pose([0, 0, -0.06, 0, 0, 1, 0])


def camera_mount(name):
    """从相机安装链节到相机坐标系，标定为 xyz 和 wxyz。"""
    return from_pose([0.06, 0, 0.01, 0, -1, 0, 0] if name == "head" else [0, 0, 0, 0, 1, -1, 0])


def base_velocity(previous, target, period):
    """只用指令历史，在上次指令的机体系内生成速度及限速后的里程。"""
    delta = target - previous
    delta[2] = (delta[2] + np.pi) % (2 * np.pi) - np.pi
    # 采用 R1 Pro 评测配置的 0.75 m/s 和 1 rad/s 限速。只积分限幅后的指令。
    distance = np.linalg.norm(delta[:2])
    if distance > 0.75 * period:
        delta[:2] *= 0.75 * period / distance
    delta[2] = np.clip(delta[2], -period, period)
    c, s = np.cos(previous[2]), np.sin(previous[2])
    local = delta.copy()
    local[:2] = delta[:2] @ np.array([[c, -s], [s, c]])
    return local / period, previous + delta


def controller_command(name, target):
    """保持原生速度和关节单位。双指由一个以米为单位的位置目标联动。"""
    if name.startswith("gripper_"):
        return target.mean().reshape(1)
    return target
