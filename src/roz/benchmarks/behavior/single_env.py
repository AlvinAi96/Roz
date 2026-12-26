"""将 OmniGibson 3.9.3 的单场景批量接口转换为适配器需要的单实例接口。"""

import os
from pathlib import Path

import numpy as np

from cap_harness.behavior.adapter import (
    BehaviorAdapter,
    CAMERA_LINKS,
    GL_TO_CV,
    _planar_pose_of,
    _planar_transform,
    _to_numpy,
    matrix_to_pose,
    RobotState,
    CameraObservation,
)
from roz.functions.kinematics.hardware_fk import fk, from_pose


def only(batch):
    if len(batch) != 1:
        raise ValueError("只允许一个场景")
    return batch[0]


def configure_controllers(config):
    """按机体系速度驱动底盘。夹爪用联动位置控制，不吸附。"""
    robot = only(config["robots"])
    if robot["action_normalize"]:
        raise ValueError("R1 Pro 要求物理单位")
    robot["grasping_mode"] = "physical"
    robot["controller_config"]["base"] = dict(
        name="HolonomicBaseJointController",
        motor_type="velocity",
        command_input_limits=None,
        use_impedances=False,
    )
    for side in ("left", "right"):
        robot["controller_config"][f"gripper_{side}"] = dict(
            name="MultiFingerGripperController",
            motor_type="position",
            mode="smooth",
            command_input_limits=None,
        )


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


class SingleTask:
    def __init__(self, task):
        self.task = task

    @property
    def object_scope(self):
        return only(self.task.object_scopes)

    def __getattr__(self, key):
        return getattr(self.task, key)


class SingleEnv:
    def __init__(self, env):
        if env.num_envs != 1:
            raise ValueError("仿真器必须以单实例运行")
        self.env = env
        self.task = SingleTask(env.task)

    @property
    def scene(self):
        return self.env.scene

    @property
    def robots(self):
        return only(self.env.robots)

    def reset(self):
        obs, info = self.env.reset()
        return only(obs), info

    def step(self, action):
        obs, rewards, ends, cuts, infos = self.env.step(action)
        return only(obs), only(rewards), only(ends), only(cuts), only(infos)


class Adapter(BehaviorAdapter):
    """用本体控制底盘和手臂。障碍物、抓持物体和通行地图不进入规划。"""

    def _create_native_environment(self, config):
        from omnigibson.controllers.controller_view import ControllerView

        configure_controllers(config)
        env = SingleEnv(super()._create_native_environment(config))
        robot = only(env.robots)
        if robot.grasping_mode != "physical":
            raise RuntimeError("必须使用物理夹爪")
        base, _ = robot.controllers["base"]
        if (
            ControllerView.get_controller_type_str(base) != "HolonomicBaseJointController"
            or ControllerView.get_motor_type(base) != "velocity"
            or ControllerView.get_command_dim(base) != 3
        ):
            raise RuntimeError("底盘必须接受机体系三轴速度")
        for side in ("left", "right"):
            group, _ = robot.controllers[f"gripper_{side}"]
            if (
                ControllerView.get_controller_type_str(group) != "MultiFingerGripperController"
                or ControllerView.get_command_dim(group) != 1
            ):
                raise RuntimeError("需要能报告物理夹持的原生联动控制器")
        return env

    def _raw_step_settle(self, min_steps, max_steps):
        # 上游用整组初始关节填充目标，首个动作前丢弃全部虚拟底盘关节。
        self._q_target[self.layout.base] = 0
        self._previous_base = np.zeros(3)
        super()._raw_step_settle(min_steps, max_steps)

    def _native_action(self):
        """按原生顺序编码控制量。执行期间也不使用真实底盘位置做误差补偿。"""
        import omnigibson as og
        import torch
        from omnigibson.controllers.controller_view import ControllerView

        robot = self.robot
        idx = self.layout.base_xy_yaw
        velocity, odom = base_velocity(
            self._previous_base, self._q_target[idx], self.control_period_s
        )
        control = self._q_target.copy()
        control[idx] = velocity
        target = self._as_tensor(control).to(og.sim.device)
        parts = []
        for name, (group, _) in robot.controllers.items():
            q = target[ControllerView.get_dof_idx(group)]
            command = controller_command(name, q)
            parts.append(ControllerView.reverse_preprocess_command(group, command))
        action = torch.cat(parts)
        if action.shape != (robot.action_dim,):
            raise RuntimeError("控制器和关节目标维度不一致")
        self._previous_base = odom
        self._q_target[idx] = odom
        return action

    def _capture_frames(self):
        self._urdf = Path(os.environ["OMNIGIBSON_DATA_PATH"]) / (
            "omnigibson-robot-assets/models/r1pro/urdf/r1pro.urdf"
        )

    def _odometry(self):
        return _planar_transform(*self._q_target[self.layout.base_xy_yaw])

    def base_pose_odom(self):
        return _planar_pose_of(self._odometry())

    def root_from_odom_planar(self, x, y, yaw):
        # 目标数组存本地里程。上游的伺服步进可以直接在这个坐标系计算。
        return x, y, yaw

    @property
    def world_from_odom(self):
        # 本地规划坐标系固定在当前底盘，虚拟平移与转向关节在规划时归零。
        return np.linalg.inv(self._odometry())

    def _link(self, name, q):
        joints = {f"torso_joint{i}": q[j] for i, j in enumerate(self.layout.trunk, 1)}
        for arm, indices in self.layout.arms.items():
            joints.update({f"{arm}_arm_joint{i}": q[j] for i, j in enumerate(indices, 1)})
        return self._odometry() @ fk(self._urdf, "base_link", name, joints)

    def get_robot_state(self):
        q = _to_numpy(self.robot.get_joint_positions())
        qd = _to_numpy(self.robot.get_joint_velocities())
        codec = self._require_codec()
        positions, velocities, poses, grippers, names = {}, {}, {}, {}, {}
        for arm in self.ARMS:
            side = codec.native_arm(arm)
            idx = self.layout.arms[side]
            positions[arm], velocities[arm] = q[idx].copy(), qd[idx].copy()
            # R1 Pro 夹爪固定工具变换，取自硬件描述中的固定关节。
            tip = self._link(side + "_gripper_link", q) @ from_pose([0, 0, -0.06, 0, 0, 1, 0])
            poses[arm] = matrix_to_pose(tip, frame=self.BASE_FRAME)
            grippers[arm] = codec.gripper_position(q, arm)
            names[arm] = tuple(str(n) for n in self.robot.arm_joint_names[side])
        return RobotState(
            joint_positions=positions,
            joint_velocities=velocities,
            end_effector_poses=poses,
            gripper_positions=grippers,
            base_frame=self.BASE_FRAME,
            joint_names=names,
            timestamp_s=self.current_time_s,
            embodiment=self.embodiment,
        )

    def _camera_observation(self, name):
        frame = self._raw_observation[self.robot.name][self._sensor_names[name]]
        rgb = np.ascontiguousarray(_to_numpy(frame["rgb"])[..., :3].astype(np.uint8))
        depth = _to_numpy(frame["depth_linear"]).astype(float)
        if depth.ndim == 3:
            depth = depth[..., 0]
        depth = np.where(np.isfinite(depth) & (depth > 0), depth, 0.0)
        # 三台相机相对于各自安装链节的固定标定，顺序为 xyz 和 wxyz。
        mount = [0.06, 0, 0.01, 0, -1, 0, 0] if name == "head" else [0, 0, 0, 0, 1, -1, 0]
        link = self._link(CAMERA_LINKS[name], _to_numpy(self.robot.get_joint_positions()))
        pose = matrix_to_pose(link @ from_pose(mount) @ GL_TO_CV, frame=self.BASE_FRAME)
        return CameraObservation(
            rgb=rgb,
            depth_m=np.ascontiguousarray(depth),
            intrinsics=self._intrinsics[name].copy(),
            frame=f"camera/{name}",
            camera_pose=pose,
            timestamp_s=self.current_time_s,
        )

    def navigate_to_pose(self, x, y, yaw):
        # 按控制指令推算行程，限制受阻时的持续控制时间。
        return super().navigate_to_pose(x, y, yaw, planner="servo", max_steps=360)

    def _base_fall_error(self):
        # 不使用仿真根节点的世界高度推断地面支撑。
        return None

    def commanded_opening(self, arm):
        """复用上一条控制目标。受阻时实测开度可能更大，回写它会卸掉夹持力。"""
        if self._q_target is None:
            raise RuntimeError("夹爪控制目标尚未初始化")
        return self._require_codec().gripper_position(self._q_target, arm)

    def planner(self):
        if self._planner is None:
            from cap_harness.behavior.planning import OmniGibsonCuroboPlanner

            class ArmPlanner(OmniGibsonCuroboPlanner):
                def _plan_exclusions(self, native_arms, goal_points):
                    return []

                def _held_objects(self):
                    return []

                def _attached_object(self, native_arm):
                    return None

                def plan_base(self, *args, **kwargs):
                    raise RuntimeError("禁用地图导航")

                def _generator_for(self):
                    generator, embodiment = super()._generator_for()
                    # 此固定版本的生成器以空世界构造。每次求解都禁止加载场景。
                    if not getattr(generator, "_roz_local", False):
                        compute = generator.compute_trajectories

                        def local_plan(**kw):
                            if kw.get("attached_obj") or not kw.get("skip_obstacle_update"):
                                raise RuntimeError("仅允许机器人本体规划")
                            q = self._adapter.robot.get_joint_positions().clone()
                            q[self._adapter.layout.base.tolist()] = 0
                            kw.update(is_local=True, initial_joint_pos=q)
                            return compute(**kw)

                        generator.compute_trajectories = local_plan
                        generator._roz_local = True
                    generator.update_obstacles = no_scene
                    return generator, embodiment

            def no_scene(ignore_objects=None):
                if ignore_objects:
                    raise RuntimeError("禁止读取场景物体")

            self._planner = ArmPlanner(self)
        return self._planner
