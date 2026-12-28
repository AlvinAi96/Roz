"""Isaac Sim 宿主侧的 X5 存档。仿真对象状态不经过策略通信。"""

import json
from pathlib import Path

from roz.runtime.checkpoint.archive import checked, digest
from .joint.base import CAMERAS


def _arrays(tree):
    if isinstance(tree, dict):
        return {k: _arrays(v) for k, v in tree.items()}
    if isinstance(tree, (list, tuple)):
        return type(tree)(map(_arrays, tree))
    if hasattr(tree, "detach"):
        return tree.detach().cpu().numpy()
    return tree


def _objects(env):
    layout = env.scene_manager.layout_manager
    for name, kind in layout.instance_type_by_env[0].items():
        if kind in ("rigid", "articulation"):
            yield name, kind, layout.get_scene_object(0, name)


def _body(obj, kind):
    state = dict(
        pose=obj.get_world_pose(),
        linear=obj.get_linear_velocity(),
        angular=obj.get_angular_velocity(),
    )
    if kind == "articulation":
        state.update(position=obj.get_joint_positions(), velocity=obj.get_joint_velocities())
    return _arrays(state)


def capture(motion, root, frame, *, initial, feedback):
    env = motion.env
    scene = env.robot_manager.scene
    controls = env.robot_manager.control_manager
    log = (root / "execution.jsonl").read_bytes()
    types = env.scene_manager.layout_manager.instance_type_by_env[0]
    state = dict(
        frame=frame,
        initial=initial,
        report=feedback,
        images={cam: digest((root / f"{frame}-{cam}.png").read_bytes()) for cam in CAMERAS},
        layout=json.loads((root / "layout.json").read_bytes()),
        length=len(log),
        prefix_sha256=digest(log),
        home=getattr(motion, "home", None),
        grip=motion.grip,
        departure=motion.departure,
        leaving=motion.leaving,
        feedback=motion.feedback(),
        fingers=motion.fingers(),
    )
    # 当前 CPU 后端无法读回变形体的所有节点。不能把根位姿当成完整物理快照。
    if set(types.values()) - {
        "rigid",
        "articulation",
        "geometry",
        "ground",
        "table",
        "room",
        "light",
    }:
        state["method"] = "confirmed_actions"
    else:
        state.update(
            robot=_arrays(scene.get_state()),
            targets={
                name: _arrays((a.data.joint_pos_target, a.data.joint_vel_target))
                for name, a in scene.articulations.items()
            },
            objects={name: _body(body, kind) for name, kind, body in _objects(env)},
            previous=_arrays(controls.prev_control),
            grippers=_arrays(controls.last_commanded_gripper),
        )
    return env.take_action_cnt[0], env.step_lim, state


def _restore_physics(env, state):
    import numpy as np
    import torch
    from omni.physx import get_physx_interface

    scene = env.robot_manager.scene
    bodies = list(_objects(env))
    if set(state["objects"]) != {n for n, _, _ in bodies} or set(scene.articulations) != set(
        state["targets"]
    ):
        raise ValueError("RoboDojo 场景结构变化")

    def tensors(tree):
        if isinstance(tree, dict):
            return {k: tensors(v) for k, v in tree.items()}
        return torch.as_tensor(tree, device=scene.device)

    scene.reset_to(tensors(state["robot"]))
    for name, a in scene.articulations.items():
        q, v = state["targets"][name]
        a.set_joint_position_target(tensors(q))
        a.set_joint_velocity_target(tensors(v))
    scene.write_data_to_sim()
    for name, kind, body in bodies:
        x = state["objects"][name]
        body.set_world_pose(*map(tensors, x["pose"]))
        if kind == "articulation":
            body.set_joint_positions(tensors(x["position"]))
            body.set_joint_velocities(tensors(x["velocity"]))
        body.set_linear_velocity(tensors(x["linear"]))
        body.set_angular_velocity(tensors(x["angular"]))
    controls = env.robot_manager.control_manager
    controls.prev_control = state["previous"]
    controls.last_commanded_gripper = state["grippers"]
    env.sim.sim.forward()
    # 单独同步渲染用的变换，不让物理引擎多走一步。
    get_physx_interface().update_transformations(True, True)
    for name, kind, body in bodies:
        expected, actual = state["objects"][name], _body(body, kind)
        for key in expected:
            if key == "pose":
                pos, quat = expected[key]
                new_pos, new_quat = actual[key]
                np.testing.assert_allclose(new_pos, pos, rtol=0, atol=1e-5)
                np.testing.assert_allclose(abs(np.dot(quat, new_quat)), 1, rtol=0, atol=1e-5)
            else:
                np.testing.assert_allclose(actual[key], expected[key], rtol=0, atol=1e-5)


def recorded_view(branch):
    """复用原动作看到的三路 RGB。读取前核对文件，禁止借用后续帧。"""
    import io
    import numpy as np
    from PIL import Image

    state = branch.state
    data = {}
    for cam in CAMERAS:
        path = branch.source.root / f"{state['frame']}-{cam}.png"
        raw = checked(path, state["images"][cam])
        with Image.open(io.BytesIO(raw)) as image:
            data[cam] = {"color": np.array(image)}
    return data


def _prefix(motion, branch):
    from XPolicyLab.utils.action_chunks import validate_action_chunk

    env, state = motion.env, branch.state
    with (branch.source.root / "execution.jsonl").open("rb") as trace:
        raw = trace.read(state["length"])
    if digest(raw) != state["prefix_sha256"]:
        raise ValueError("前置动作文件已更改")
    rows = list(map(json.loads, raw.splitlines()))
    if (
        len(rows) != state["frame"] - 1
        or sum(len(r["steps"]) for r in rows) != branch.ticket["step"]
    ):
        raise ValueError("动作数与快照不一致")
    refresh = True
    for i, row in enumerate(rows, 1):
        if i != row["frame"] or len(row["steps"]) != row["report"]["executed"]:
            raise ValueError("前置动作的确认记录不完整")
        if refresh:
            env.get_obs()
        refresh = bool(row["steps"])
        if refresh:
            validate_action_chunk([s["action"] for s in row["steps"]], env)
        for step in row["steps"]:
            env.take_action(step["action"])
            _check(motion, step["pose"], step["fingers"])


def _check(motion, pose, fingers):
    import numpy as np

    feedback, openings = motion.feedback(), motion.fingers()
    for side in feedback:
        np.testing.assert_allclose(feedback[side], pose[side], rtol=0, atol=1e-5)
        np.testing.assert_allclose(openings[side], fingers[side], rtol=0, atol=1e-5)


def restore(motion, branch, method):
    state, env = branch.state, motion.env
    if (
        env.take_action_cnt[0] != 0
        or env.step_lim != branch.ticket["steps_limit"]
        or json.loads((branch.out / "layout.json").read_bytes()) != state["layout"]
    ):
        raise ValueError("需要相同的初态和步数上限")
    if method == "confirmed_actions":
        _prefix(motion, branch)
    elif method == "checkpoint" and "robot" in state:
        _restore_physics(env, state)
        env.take_action_cnt[0] = branch.ticket["step"]
    else:
        raise ValueError("该场景须显式使用 --from-actions")
    _check(motion, state["feedback"], state["fingers"])
    if state["home"] is not None:
        motion.home = state["home"]
    motion.grip = state["grip"]
    motion.departure = state["departure"]
    motion.leaving = state["leaving"]


def _launch(branch, method):
    import fcntl
    import os
    import subprocess
    import uuid

    from roz import settings
    from roz.runtime.checkpoint.archive import encoded, write

    code = Path(__file__).resolve().parents[4] / "scripts" / "robodojo"
    work = Path(os.environ["WORK"]).resolve(strict=True)
    task = branch.case["task"]
    names = {row["task"] for row in settings.read(settings.suite_dir("robodojo") / "tasks.json")}
    if task not in names or branch.case["seed"] != 0:
        raise ValueError("不支持的 RoboDojo 场景")
    ticket = dict(
        source=str(branch.source.root),
        sha256=branch.source.sha256,
        method=method,
        operation=branch.ticket["operation"],
        request=branch.operation if branch.revised else None,
    )
    write(branch.out / "request.json", encoded(ticket))
    env = dict(
        os.environ,
        CODE=str(code),
        R=os.environ["DOJO"],
        ROZ_HOST_SECONDS=str(settings.run_config("robodojo")["limits"]["host_seconds"]),
        ROBODOJO_RUN_ID="debug_" + uuid.uuid4().hex,
        ROZ_DOJO_EPISODE_DIR=str(branch.out),
    )
    with (work / "batch.lock").open("a") as lock, (branch.out / "host.log").open("x") as log:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        subprocess.run(
            ["bash", code / "host.sh", task, "RozJoint", "1", "debug"],
            cwd=work,
            env=env,
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    with (branch.out / "host.log").open("rb") as log:
        if any(b"[Eval] unhandled exception" in line for line in log):
            raise RuntimeError("仿真宿主异常退出，详见调试目录中的 host.log")
    raw = (branch.out / "control" / "replay.json").read_bytes()
    result = json.loads(raw)
    if result["source_sha256"] != branch.source.sha256 or result["method"] != method:
        raise ValueError("恢复回执不匹配")
    write(branch.out / "replay.json", raw)
    return result


def replay(branch):
    if branch.ticket["method"] != "checkpoint":
        raise ValueError("此场景不能直接写回，请使用 --from-actions 核对已执行前缀")
    return _launch(branch, "checkpoint")


def from_actions(branch):
    return _launch(branch, "confirmed_actions")
