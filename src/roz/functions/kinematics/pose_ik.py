"""将基座系抓取位姿转换到独立硬件坐标系，并复核外部求解结果。"""

from roz.contracts import finite_vector
from roz.robots.arm_chain import arm_chain
from roz.runtime.client import Client, SessionError
from roz.functions.kinematics.solver import rotation_error


def world_target(hardware, pose):
    """按声明的基座系或世界系转换。抓取候选继续沿用测量返回的基座系。"""
    import numpy as np

    if not isinstance(pose, dict) or pose.get("frame") not in ("base", "world"):
        raise ValueError("目标位姿须声明 frame=base 或 frame=world")
    if "candidate_id" in pose and pose["frame"] != "base":
        raise ValueError("测量生成的抓取位姿必须保留 frame=base")
    position = np.array(finite_vector(pose.get("position"), 3))
    quat = np.array(finite_vector(pose.get("quaternion_wxyz"), 4))
    if abs(np.linalg.norm(quat) - 1) > 0.0001:
        raise ValueError("需要 wxyz 单位四元数")
    rotation = np.empty(9)
    hardware.mj.mju_quat2Mat(rotation, quat / np.linalg.norm(quat))
    rotation = rotation.reshape(3, 3)
    if pose["frame"] == "base":
        base = hardware.data.xmat[1].reshape(3, 3)
        position = hardware.data.xpos[1] + base @ position
        rotation = base @ rotation
    hardware.mj.mju_mat2Quat(quat, rotation.ravel())
    return position, rotation, np.r_[quat, position].tolist()


def verify_fk(hardware, q, reported):
    """拒绝链定义、轴顺序或末端参考点不一致的结果。"""
    import numpy as np

    p, R, _ = hardware.evaluate(q)
    pose = np.array(finite_vector(reported, 7))
    matrix = np.empty(9)
    hardware.mj.mju_quat2Mat(matrix, pose[:4])
    if np.linalg.norm(p - pose[4:]) > 1e-5 or np.linalg.norm(R - matrix.reshape(3, 3)) > 1e-4:
        raise ValueError("PyRoki 与独立机械臂模型的正向运动学不一致")
    return p, R


def inverse_kinematics(address, hardware, target_pose, *, start=None):
    """PyRoki 返回数值也可能未收敛。以独立正解、限位及目标误差为准。"""
    import numpy as np

    start = hardware.current_q.tolist() if start is None else start
    goal, orientation, request = world_target(hardware, target_pose)
    try:
        answer = Client(address, timeout=60).call(
            "inverse_kinematics",
            chain=arm_chain(hardware),
            start=start,
            target=request,
        )
        q = np.array(finite_vector(answer["joints"], len(hardware.current_q)))
        verify_fk(hardware, start, answer["start_fk"])
        p, R = verify_fk(hardware, q, answer["end_fk"])
    except (SessionError, ValueError, TypeError, KeyError) as error:
        return dict(
            status="UNKNOWN", reason="PyRoki 服务不可用或正解复核失败", error=type(error).__name__
        )
    error = float(np.linalg.norm(p - goal))
    angle = float(np.linalg.norm(rotation_error(R, orientation)))
    info = dict(
        solver="PyRoki",
        position_error_m=error,
        orientation_error_rad=angle,
        chain_sha256=answer.get("chain_sha256"),
    )
    if np.any(q < hardware.limits[:, 0]) or np.any(q > hardware.limits[:, 1]):
        return dict(**info, status="FAIL", reason="关节逆解超出限位")
    if error > 0.002 or angle > 0.02:
        return dict(**info, status="UNKNOWN", reason="目标误差超限，当前起点未找到可用逆解")
    return dict(**info, status="PASS", joints=q.tolist(), reason="正解误差与关节限位已复核")
