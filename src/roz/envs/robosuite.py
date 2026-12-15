"""Robosuite 1.4 和 MuJoCo 的操作环境适配。环境配置参考 ASPIRE，源码独立编写。来源见 docs/provenance.md。"""

import hashlib
import io
import math
import os

from roz.contracts import Check, Verdict, finite_vector


class RobosuiteManipulation:
    name = "robosuite-lift"
    controller_name = "OSC_POSE"
    capture_resolutions = (256, 512)

    def __init__(self, seed, horizon, *, robot="Panda", task="Lift", name=None, controller=None):
        if robot not in ("Panda", "UR5e") or task not in ("Lift", "Stack"):
            raise ValueError("supported profiles: Panda/UR5e, Lift/Stack")
        self.robot_name, self.task_name = robot, task
        if controller is not None:
            self.controller_name = controller
        if self.controller_name not in ("OSC_POSE", "JOINT_POSITION"):
            raise ValueError("unsupported controller")
        from roz.envs.registry import PROFILES

        expected = next(
            p.name
            for p in PROFILES.values()
            if (p.robot, p.task, p.controller) == (robot, task, self.controller_name)
        )
        if name is not None and name != expected:
            raise ValueError("profile name disagrees with robot/task/controller")
        self.name = expected
        os.environ.setdefault("MUJOCO_GL", "egl")
        import mujoco
        import numpy as np
        import robosuite as suite
        from robosuite.controllers import load_controller_config

        self.np, self.mj = np, mujoco
        np.random.seed(seed)
        self.env = suite.make(
            task,
            robots=robot,
            gripper_types="PandaGripper",
            controller_configs=load_controller_config(default_controller=self.controller_name),
            initialization_noise=None,
            has_renderer=False,
            has_offscreen_renderer=True,
            use_camera_obs=True,
            camera_names=["agentview", "robot0_eye_in_hand"],
            camera_heights=256,
            camera_widths=256,
            camera_depths=True,
            horizon=horizon,
            control_freq=20,
            reward_shaping=False,
            ignore_done=False,
        )
        self.raw = self.env.reset()
        self.horizon = horizon
        self.home_joints = self.env.sim.data.qpos[self.env.robots[0]._ref_joint_pos_indexes].copy()
        names = ("cube",) if task == "Lift" else ("cubeA", "cubeB")
        self.manipulation_objects = {
            key: (getattr(self.env, key), getattr(self.env, key + "_body_id")) for key in names
        }
        self.grasp_prior = {
            "gripper": type(self.env.robots[0].gripper).__name__,
            "robot": robot,
            "closing_axis": "grip site local X",
            "maximum_opening_m": 0.08,
            "assumed_top_insertion_m": 0.015,
            "approach_offset_m": 0.12,
            "scope": "box-like object with accessible horizontal top; hidden geometry unknown; explicit model priors",
        }

    def observe(self):
        raw = self.raw
        low, high = self.env.action_spec
        quaternion = self.np.empty(4)
        self.mj.mju_mat2Quat(
            quaternion, self.env.sim.data.site_xmat[self.env.robots[0].eef_site_id].ravel()
        )
        objects = {
            name: {
                "position": self.env.sim.data.body_xpos[body].tolist(),
                "quaternion_wxyz": self.env.sim.data.body_xquat[body].tolist(),
                "color": "green" if name == "cubeB" else "red",
                "source": "privileged simulator object state",
            }
            for name, (_, body) in self.manipulation_objects.items()
        }
        result = {
            "backend": self.name,
            "eef": raw["robot0_eef_pos"].tolist(),
            "eef_quaternion_wxyz": quaternion.tolist(),
            "objects": objects,
            "robot": self.robot_name,
            "task_id": self.task_name,
            "gripper_model": type(self.env.robots[0].gripper).__name__,
            "joints": self.env.sim.data.qpos[self.env.robots[0]._ref_joint_pos_indexes].tolist(),
            "gripper_qpos": raw["robot0_gripper_qpos"].tolist(),
            "frame": "world",
            "units": "meters",
            "measurement": "simulator ground truth (privileged)",
            "steps": self.env.timestep,
            "action_dim": len(low),
            "action_bounds": [low.tolist(), high.tolist()],
            "horizon": self.horizon,
            "task": (
                "lift cube (Robosuite native Lift success)"
                if self.task_name == "Lift"
                else "stack red cubeA onto green cubeB (Robosuite native Stack success)"
            ),
            "camera": "agentview",
            "cameras": ["agentview", "robot0_eye_in_hand"],
            "camera_calibration": self._calibration("agentview"),
            "controller": self.controller_name,
            "action_semantics": (
                "JOINT_POSITION normalized joint deltas + gripper; positive closes"
                if self.controller_name == "JOINT_POSITION"
                else "OSC_POSE normalized delta xyz, rotation-vector, gripper; positive closes"
            ),
        }
        controller = self.env.robots[0].controller
        result["control_spec"] = {
            "input_min": self.np.asarray(controller.input_min).tolist(),
            "input_max": self.np.asarray(controller.input_max).tolist(),
            "output_min": self.np.asarray(controller.output_min).tolist(),
            "output_max": self.np.asarray(controller.output_max).tolist(),
            "control_frequency_hz": float(self.env.control_freq),
            "output_units": "radians per arm joint"
            if self.controller_name == "JOINT_POSITION"
            else "xyz metres then rotation-vector radians",
            "gripper_action": "-1 opens, +1 closes; this is a command, not grasp evidence",
        }
        if self.task_name == "Lift":
            result["cube"] = objects["cube"]["position"]
        return result

    def kinematic_model(self):
        from roz.envs.kinematics import MuJoCoKinematics

        return MuJoCoKinematics(self)

    def robot_description(self):
        """Only hardware specification, base calibration and joint encoders.

        robot_model is the unmerged robot MJCF, not env.sim.model. Never export
        the full scene XML or obtain attachment information from native checks.
        """
        robot = self.env.robots[0]
        names = list(robot.robot_joints) + list(robot.gripper.joints)
        import xml.etree.ElementTree as ET

        hardware = ET.fromstring(robot.robot_model.get_xml())
        compiler = hardware.find("compiler")
        if compiler is None:
            compiler = ET.SubElement(hardware, "compiler")
        # Robosuite stores hardware angles/ranges in radians; the standalone
        # fragment does not inherit the arena's compiler declaration.
        compiler.set("angle", "radian")
        return {
            "xml": ET.tostring(hardware, encoding="unicode"),
            "arm_joints": list(robot.robot_joints),
            "eef_site": self.env.sim.model.site_id2name(robot.eef_site_id),
            "joint_positions": {
                name: float(
                    self.env.sim.data.qpos[
                        self.env.sim.model.jnt_qposadr[self.env.sim.model.joint_name2id(name)]
                    ]
                )
                for name in names
            },
            "source": "robot hardware specification and encoders; no environment model export",
        }

    def joint_action(self, target, gripper):
        if self.controller_name != "JOINT_POSITION":
            raise ValueError("joint-path execution requires a JOINT_POSITION profile")
        np, controller = self.np, self.env.robots[0].controller
        current = self.env.sim.data.qpos[self.env.robots[0]._ref_joint_pos_indexes]
        scale = (controller.output_max - controller.output_min) / (
            controller.input_max - controller.input_min
        )
        output_mid = (controller.output_max + controller.output_min) / 2
        input_mid = (controller.input_max + controller.input_min) / 2
        action = (np.asarray(target) - current - output_mid) / scale + input_mid
        action = np.clip(action, controller.input_min, controller.input_max)
        return action.tolist() + [gripper]

    def _calibration(self, camera, width=256, height=256):
        """从相机光学系（右下前）变换至机器人根坐标系，位置单位为米。"""
        env, np = self.env, self.np
        cid = env.sim.model.camera_name2id(camera)
        fovy = float(env.sim.model.cam_fovy[cid])
        focal = height / 2 / math.tan(math.radians(fovy) / 2)
        # 固定机位和手眼相机均在拍摄瞬间取外参。只用相机和机器人基座标定。
        base_name = env.robots[0].robot_model.root_body
        base_id = env.sim.model.body_name2id(base_name)
        base_R_world = np.asarray(env.sim.data.body_xmat[base_id]).reshape(3, 3).T
        camera_R = np.asarray(env.sim.data.cam_xmat[cid]).reshape(3, 3)
        transform = np.eye(4)
        transform[:3, :3] = base_R_world @ camera_R @ np.diag([1.0, -1.0, -1.0])
        transform[:3, 3] = base_R_world @ (
            env.sim.data.cam_xpos[cid] - env.sim.data.body_xpos[base_id]
        )
        return {
            "T_base_from_camera": transform.tolist(),
            "width": width,
            "height": height,
            "intrinsics": [[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1]],
            "world_position": env.sim.data.cam_xpos[cid].tolist(),
            "world_rotation": np.asarray(env.sim.data.cam_xmat[cid]).reshape(3, 3).tolist(),
            "camera_convention": "mujoco_opengl",
            "image_origin": "top_left",
            "convention": "MuJoCo camera looks along local -Z, +Y up; PNG vertically flipped",
        }

    def capture_rgbd(self, camera="agentview", resolution=None):
        if camera not in ("agentview", "robot0_eye_in_hand"):
            raise ValueError("camera must be agentview or robot0_eye_in_hand")
        env = self.env
        if resolution is not None and (
            type(resolution) is not int or resolution not in self.capture_resolutions
        ):
            raise ValueError("capture resolution must be 256 or 512")
        size = resolution or 256
        if size == 256:
            rgb = self.raw[camera + "_image"][::-1].copy()
            normalized = self.raw[camera + "_depth"][::-1, :, 0].astype(float)
        else:
            # More visible pixels from the same camera/FOV, without advancing
            # physics or exposing scene labels. The renderer may resize its FBO
            # through model.vis: restore those settings so capture does not
            # invalidate a previously saved physical-model checkpoint hash.
            visual = env.sim.model.vis.global_
            original_size = (int(visual.offwidth), int(visual.offheight))
            try:
                raw_rgb, raw_depth = env.sim.render(
                    width=size, height=size, camera_name=camera, depth=True
                )
                rgb = raw_rgb[::-1].copy()
                normalized = raw_depth[::-1].astype(float)
            finally:
                visual.offwidth, visual.offheight = original_size
        near = float(env.sim.model.vis.map.znear) * float(env.sim.model.stat.extent)
        far = float(env.sim.model.vis.map.zfar) * float(env.sim.model.stat.extent)
        metric = near / (1.0 - normalized * (1.0 - near / far))
        return rgb, metric, self._calibration(camera, size, size), env.sim.data.time

    def step(self, action):
        action = finite_vector(action, self.env.action_dim)
        low, high = self.env.action_spec
        if self.np.any(action < low) or self.np.any(action > high):
            raise ValueError("action exceeds backend bounds")
        self.raw, reward, done, _ = self.env.step(self.np.asarray(action))
        return {**self.observe(), "reward": float(reward), "terminated": bool(done)}

    def snapshot(self):
        env, np, mj = self.env, self.np, self.mj
        spec = mj.mjtState.mjSTATE_INTEGRATION
        model, data = env.sim.model._model, env.sim.data._data
        state = np.empty(mj.mj_stateSize(model, spec))
        mj.mj_getState(model, data, state, spec)
        controller = env.robots[0].controller
        fields = (
            ("goal_qpos", "kp", "kd")
            if self.controller_name == "JOINT_POSITION"
            else ("goal_pos", "goal_ori", "ori_ref", "relative_ori", "kp", "kd")
        )
        goals = {
            key: (
                getattr(controller, key).tolist()
                if isinstance(getattr(controller, key), np.ndarray)
                else getattr(controller, key)
            )
            for key in fields
        }
        # get_xml 使用进程中最后编译的 XML。规划器加载独立机械臂后，
        # 它可能与本环境无关。直接序列化当前物理模型，积分状态仍单独保存。
        binary = np.empty(mj.mj_sizeModel(model), dtype=np.uint8)
        mj.mj_saveModel(model, buffer=binary)
        rng = np.random.get_state()
        return {
            "integration": state.tolist(),
            "controller": goals,
            "controller_type": self.controller_name,
            "gripper": env.robots[0].gripper.current_action.tolist(),
            "timestep": env.timestep,
            "cur_time": env.cur_time,
            "done": env.done,
            "rng": [rng[0], rng[1].tolist(), rng[2], rng[3], rng[4]],
            "model_sha256": hashlib.sha256(binary).hexdigest(),
            "model_format": "mjb",
        }

    def restore(self, state):
        env, np, mj = self.env, self.np, self.mj
        current = self.snapshot()
        if (
            state["model_sha256"] != current["model_sha256"]
            or state.get("controller_type", "OSC_POSE") != self.controller_name
        ):
            raise ValueError("checkpoint belongs to a different MuJoCo model")
        mj.mj_setState(
            env.sim.model._model,
            env.sim.data._data,
            np.array(state["integration"]),
            mj.mjtState.mjSTATE_INTEGRATION,
        )
        env.sim.forward()
        for key, value in state["controller"].items():
            setattr(
                env.robots[0].controller, key, np.array(value) if isinstance(value, list) else value
            )
        env.robots[0].controller.update(force=True)
        env.robots[0].gripper.current_action = np.array(state["gripper"])
        env.timestep, env.cur_time, env.done = state["timestep"], state["cur_time"], state["done"]
        for obs in env._observables.values():
            obs.reset()
        self.raw = env._get_observations(force_update=True)
        # mj_forward recomputes solver warm-start entries. Keep the derived
        # transforms above, then reinstate the exact integration state so the
        # next control step starts with the saved solver history as well.
        mj.mj_setState(
            env.sim.model._model,
            env.sim.data._data,
            np.array(state["integration"]),
            mj.mjtState.mjSTATE_INTEGRATION,
        )
        rng = state["rng"]
        np.random.set_state((rng[0], np.array(rng[1], dtype="uint32"), rng[2], rng[3], rng[4]))

    def check(self, predicate):
        kind = predicate.get("kind")
        env = self.env
        if kind == "task_success":
            ok = bool(env._check_success())
        elif kind in ("grasped", "object_at", "object_lifted", "objects_in_contact"):
            requested = predicate.get("object")
            if requested is None and kind != "grasped":
                return Check(
                    Verdict.UNKNOWN,
                    "object name required",
                    {"available": list(self.manipulation_objects)},
                )
            names = list(self.manipulation_objects) if requested is None else [requested]
            if any(name not in self.manipulation_objects for name in names):
                return Check(
                    Verdict.UNKNOWN,
                    "unknown object",
                    {"available": list(self.manipulation_objects)},
                )
            if kind == "grasped":
                ok = any(
                    env._check_grasp(env.robots[0].gripper, self.manipulation_objects[name][0])
                    for name in names
                )
            elif kind == "object_at":
                target = finite_vector(predicate["position"], 3)
                tolerance = float(predicate.get("tolerance", 0.02))
                if not math.isfinite(tolerance) or tolerance <= 0:
                    raise ValueError("tolerance must be positive and finite")
                body = self.manipulation_objects[requested][1]
                ok = float(self.np.linalg.norm(env.sim.data.body_xpos[body] - target)) <= tolerance
            elif kind == "object_lifted":
                margin = float(predicate.get("margin", 0.08))
                if not math.isfinite(margin) or margin <= 0:
                    raise ValueError("margin must be positive and finite")
                body = self.manipulation_objects[requested][1]
                ok = float(env.sim.data.body_xpos[body][2]) > float(env.table_offset[2]) + margin
            else:
                other = predicate.get("other")
                if other not in self.manipulation_objects or other == requested:
                    return Check(Verdict.UNKNOWN, "two distinct known objects required")
                ok = bool(
                    env.check_contact(
                        self.manipulation_objects[requested][0], self.manipulation_objects[other][0]
                    )
                )
        elif kind == "eef_at":
            target = finite_vector(predicate["position"], 3)
            tolerance = float(predicate.get("tolerance", 0.02))
            if not math.isfinite(tolerance) or tolerance <= 0:
                raise ValueError("tolerance must be positive and finite")
            ok = bool(self.np.linalg.norm(self.raw["robot0_eef_pos"] - target) <= tolerance)
        else:
            return Check(Verdict.UNKNOWN, "unsupported predicate", {"predicate": predicate})
        return Check(
            Verdict.PASS if ok else Verdict.FAIL,
            "native simulator predicate",
            {"predicate": predicate, "observation": self.observe()},
        )

    def frame(self):
        from PIL import Image

        output = io.BytesIO()
        Image.fromarray(self.raw["agentview_image"][::-1]).save(output, format="PNG")
        return output.getvalue()

    def close(self):
        self.env.close()


class RobosuiteLift(RobosuiteManipulation):
    """Backward compatible Panda Lift OSC profile."""


class RobosuiteLiftJoint(RobosuiteLift):
    name = "robosuite-lift-joint"
    controller_name = "JOINT_POSITION"
