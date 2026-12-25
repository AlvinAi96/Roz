"""将 LIBERO 的 OSC_POSE 动作转换为单步关节指令。"""

from roz.contracts import finite_vector
from roz.functions.kinematics.pose_ik import inverse_kinematics


def native_action(raw, low, high):
    """按 Robosuite 执行边界裁剪，保留夹爪的原始方向约定。"""
    return [min(b, max(a, x)) for x, a, b in zip(finite_vector(raw, 7), low, high, strict=True)]


def absolute_pose(action, position_world, rotation_world, origin_base, axes_base, osc_config):
    """先做 OSC 的线性缩放，再将世界系平移和左乘旋转变到基座系。"""
    import numpy as np
    from scipy.spatial.transform import Rotation

    input_min = np.asarray(osc_config["input_min"])
    input_max = np.asarray(osc_config["input_max"])
    output_min = np.asarray(osc_config["output_min"])
    output_max = np.asarray(osc_config["output_max"])
    scaled = output_min + (np.asarray(action[:6]) - input_min) * (
        (output_max - output_min) / (input_max - input_min)
    )
    xyz = axes_base.T @ (position_world + scaled[:3] - origin_base)
    world_target = Rotation.from_rotvec(scaled[3:]).as_matrix() @ rotation_world
    x, y, z, w = Rotation.from_matrix(axes_base.T @ world_target).as_quat()
    return dict(frame="base", position=xyz.tolist(), quaternion_wxyz=[w, x, y, z])


def convert(session, raw, observation):
    """每次只从最新关节状态换算一条动作。逆解失败不推进环境。"""

    def fail(reason):
        return dict(action=None, reason=reason)

    controller = observation["controller"]
    if controller == "OSC_POSE":
        return dict(action=native_action(raw, *observation["action_bounds"]), mode=controller)
    if controller != "JOINT_POSITION" or not session.sensor_motion.pyroki_socket:
        return fail("关节模式需要 PyRoki")
    hardware = session.motion._model()
    if hardware is None:
        return fail("缺少机械臂模型")
    config = session.backend.vla_osc_config()
    action = native_action(raw, [-1.0] * 7, [1.0] * 7)
    position, rotation, _ = hardware.evaluate(hardware.current_q)
    target = absolute_pose(
        action,
        position,
        rotation,
        hardware.data.xpos[1],
        hardware.data.xmat[1].reshape(3, 3),
        config,
    )
    ik = inverse_kinematics(session.sensor_motion.pyroki_socket, hardware, target)
    if ik["status"] != "PASS":
        return dict(action=None, reason="末端增量未得到可用的关节逆解", target=target, ik=ik)
    return dict(
        action=session.backend.joint_action(ik["joints"], action[-1]),
        mode=controller,
        target=target,
        ik=ik,
    )
