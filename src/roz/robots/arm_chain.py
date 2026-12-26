"""将独立硬件模型转成串联运动链。服务只接收轴、关节间位移、限位和末端固定变换。"""


def arm_chain(hardware):
    """在零位把关节局部轴统一到世界方向。每个关节原点位于自身轴上。"""
    import numpy as np

    mj, model = hardware.mj, hardware.model
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    joints = []
    parent = int(model.site_bodyid[hardware.site])
    while parent:
        if model.body_jntnum[parent] > 1:
            raise ValueError("串联模型每节只支持一个转动关节")
        if model.body_jntnum[parent]:
            joints.append(int(model.body_jntadr[parent]))
        parent = int(model.body_parentid[parent])
    joints.reverse()
    if not joints or not np.array_equal(model.jnt_qposadr[joints], hardware.q_indices):
        raise ValueError("末端到基座的关节顺序与编码器不一致")
    if np.any(model.jnt_type[joints] != mj.mjtJoint.mjJNT_HINGE) or np.any(
        model.qpos0[hardware.q_indices]
    ):
        raise ValueError("仅支持零参考角的转动关节")
    anchors = data.xanchor[joints]
    tool = np.eye(4)
    tool[:3, :3] = data.site_xmat[hardware.site].reshape(3, 3)
    tool[:3, 3] = data.site_xpos[hardware.site] - anchors[-1]
    return dict(
        offsets=np.diff(anchors, axis=0, prepend=np.zeros((1, 3))).tolist(),
        axes=data.xaxis[joints].tolist(),
        limits=hardware.limits.tolist(),
        tool=tool.tolist(),
    )
