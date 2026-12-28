"""只在 OmniGibson 宿主保存、恢复物理状态。里程计继续使用原指令积分。"""

from dataclasses import replace
import os
import numpy as np

from .adapter import INTERFACE, LIMITS


def capture(bridge):
    robot = bridge.robot
    sim = robot._og.sim
    state = dict(
        physics=sim.dump_state(serialized=True).detach().cpu().numpy(),
        measured=robot.robot.get_joint_positions().detach().cpu().numpy(),
        target=robot._q_target.copy(),
        odometry=robot._previous_base.copy(),
        episode_steps=robot.native_env.env.episode_steps.detach().cpu().numpy(),
        calls=bridge.calls,
        cameras={name: (camera.rgb, camera.depth_m) for name, camera in bridge.obs.cameras.items()},
    )
    return bridge.observer.count, LIMITS["steps"], state


class DebugSteps:
    """调试不启动官方裁判，沿用原控制计数和上限。"""

    def __init__(self):
        self.count = 0
        self.error = None

    def on_reset(self, obs, record):
        pass

    def before_step(self, action):
        from roz.checks.common.budget import guard_deadline

        guard_deadline()
        if self.count >= LIMITS["steps"]:
            raise RuntimeError("控制步数已耗尽")

    def after_step(self, action, result):
        if not result.ok:
            self.error = "控制失败"
            raise RuntimeError(self.error)
        self.count += 1


def _physical_state(sim, packed):
    # OmniGibson 的 AABB._load_state 不写回包围盒，它由下一个物理步重新计算。
    # 比较时只归一化这一项派生缓存，保留全部位姿、速度和控制器状态。
    tree, count = sim.deserialize(packed.clone())
    if count != packed.numel():
        raise ValueError("仿真状态长度不符")
    for scene in tree.values():
        for obj in scene["registry"]["object_registry"].values():
            bounds = obj.get("non_kin", {}).get("AABB")
            if bounds is not None:
                bounds["aabb"].zero_()
    return sim.serialize(tree)


def restore(robot, branch):
    import torch
    from .backend import only

    state, t = branch.state, branch.ticket
    sim = robot._og.sim
    env = robot.native_env.env
    baseline = sim.dump_state(serialized=True)
    data = torch.as_tensor(state["physics"], device=baseline.device)
    if (
        LIMITS["steps"] != t["steps_limit"]
        or data.shape != baseline.shape
        or data.dtype != baseline.dtype
        or not torch.isfinite(data).all()
        or state["target"].shape != robot._q_target.shape
        or state["odometry"].shape != robot._previous_base.shape
    ):
        raise ValueError("场景状态、关节数量或控制上限已变")
    sim.load_state(data, serialized=True)
    robot._q_target = state["target"].copy()
    robot._previous_base = state["odometry"].copy()
    robot._elapsed_steps = t["step"]
    env.episode_steps.copy_(torch.as_tensor(state["episode_steps"]))
    # 只让渲染管线刷新，不额外推进一个物理步。
    for _ in range(3):
        sim.render()
    robot._raw_observation = only(env.get_obs()[0])
    restored = sim.dump_state(serialized=True)
    if not torch.allclose(
        _physical_state(sim, restored), _physical_state(sim, data), atol=1e-4, rtol=1e-5
    ):
        raise ValueError("回读物理状态与存档不符")
    actual = robot.robot.get_joint_positions().detach().cpu().numpy()
    np.testing.assert_allclose(actual, state["measured"], atol=1e-4, rtol=0)


def replay(branch):
    from PIL import Image
    from roz import settings
    from .backend import Adapter, activate_device
    from .bridge import Bridge, CAMERAS

    allowed = settings.run_config("behavior")
    tasks = settings.read(settings.suite_dir("behavior") / "tasks.json")
    if branch.case["task"] not in tasks or branch.case["seed"] not in (
        *allowed["seeds"],
        allowed["smoke_seed"],
    ):
        raise ValueError("BEHAVIOR 任务或实例不在当前配置内")

    def frames(label):
        for camera in CAMERAS:
            Image.fromarray(bridge.obs.cameras[camera].rgb).save(
                branch.out / f"{label}-{camera}.png"
            )

    steps = DebugSteps()
    robot = Adapter(
        run_observer=steps, gpu_id=activate_device(), data_root=os.environ["OMNIGIBSON_DATA_PATH"]
    )
    try:
        robot.reset(branch.case["task"], branch.case["seed"])
        restore(robot, branch)
        steps.count = branch.ticket["step"]
        bridge = Bridge(robot, steps, branch.out)
        bridge.calls = branch.state["calls"]
        bridge.obs = robot.get_observation()
        frames("rendered")
        cameras = {}
        for name in CAMERAS:
            rgb, depth = branch.state["cameras"][name]
            camera = bridge.obs.cameras[name]
            if rgb.shape != camera.rgb.shape or depth.shape != camera.depth_m.shape:
                raise ValueError("相机规格与存档不符")
            cameras[name] = replace(camera, rgb=rgb, depth_m=depth)
        bridge.obs = replace(bridge.obs, cameras=cameras)
        frames("before")
        report = branch.run(INTERFACE, bridge.handle, lambda: steps.count, before=bridge.state())
        frames("after")
        return report
    finally:
        robot.close()
