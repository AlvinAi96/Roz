"""SAPIEN 宿主存档。只把原回合可见的传感器缓存恢复到操作接口。"""

from .control import SIDES

_OBJECT_FIELDS = ("items", "labels", "serial", "first", "planes", "held")


def _layout(scene):
    return (
        [a.name for a in scene.get_all_actors()],
        [[j.name for j in a.get_active_joints()] for a in scene.get_all_articulations()],
    )


def capture(env, episode):
    state = dict(
        layout=_layout(env.scene),
        physics=env.scene.physx_system.pack(),
        joints={s: episode.control.read(s).copy() for s in SIDES},
        camera=episode.camera,
        before_motion=episode.before_motion,
        calls=episode.count,
        review=(episode.review.home, episode.review.used, episode.review.blocked),
        objects={k: getattr(episode.objects, k) for k in _OBJECT_FIELDS},
    )
    return env.take_action_cnt, env.step_lim, state


def restore(env, episode, branch):
    import numpy as np

    state, ticket = branch.state, branch.ticket
    sim = env.scene.physx_system
    blob = state["physics"]
    current = sim.pack()
    if (
        env.step_lim != ticket["steps_limit"]
        or _layout(env.scene) != state["layout"]
        or not isinstance(blob, bytes)
        or len(blob) != len(current)
    ):
        raise ValueError("场景结构、物理格式或步数上限已变")
    # 相同初态不重复写入物理引擎，避免刷新接触缓存。
    if ticket["step"] != 0 or current != blob:
        sim.unpack(blob)
        if sim.pack() != blob:
            raise ValueError("物理状态未通过写回核验")
    for side in SIDES:
        joints = state["joints"][side]
        # 夹爪的归一化目标属于控制器，不包含在 PhysX 刚体状态内。
        setattr(env.robot, side + "_gripper_val", float(joints[-1]))
        np.testing.assert_allclose(episode.control.read(side), joints, atol=1e-6, rtol=0)
    env.take_action_cnt = ticket["step"]
    episode.camera, episode.before_motion = state["camera"], state["before_motion"]
    episode.count = state["calls"]
    episode.review.home, episode.review.used, episode.review.blocked = state["review"]
    for key in _OBJECT_FIELDS:
        setattr(episode.objects, key, state["objects"][key])


def replay(branch):
    from PIL import Image
    from .adapter import INTERFACE
    from .backend import RobotPort, start
    from .episode import Episode

    env = start(branch.case["task"], branch.case["seed"])
    try:
        port = RobotPort(env)
        episode = Episode(port, branch.out)
        restore(env, episode, branch)
        # 新渲染只用于调试取证。原操作使用的是快照内的传感器帧和当时的引用编号。
        Image.fromarray(port.capture()["rgb"]).save(branch.out / "before.png")
        result = branch.run(
            INTERFACE, episode.handle, lambda: port.steps, before=port.control.state()
        )
        Image.fromarray(port.capture()["rgb"]).save(branch.out / "after.png")
        return result
    finally:
        env.close_env()
