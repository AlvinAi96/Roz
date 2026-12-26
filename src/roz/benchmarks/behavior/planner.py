"""BEHAVIOR 只允许在机器人自身坐标系内做手臂规划。"""

import os
from pathlib import Path

from cap_harness.behavior.planning import (
    BASE_PRISMATIC_LIMIT_M,
    COLLISION_ACTIVATION_DISTANCE_M,
    OmniGibsonCuroboPlanner,
    locked_torso_config,
)


class ArmPlanner(OmniGibsonCuroboPlanner):
    def _plan_exclusions(self, native_arms, goal_points):
        return []

    def _held_objects(self):
        return []

    def _attached_object(self, native_arm):
        return None

    def plan_base(self, *args, **kwargs):
        raise RuntimeError("禁用地图导航")

    def _initial_joints(self):
        q = self._adapter.robot.get_joint_positions().clone()
        q[self._adapter.layout.base.tolist()] = 0
        return q

    def _generator_for(self):
        if self._generator is not None:
            return self._generator, self._embodiment

        # Kit 启动后再载入。上游生成器默认选 cuda:0，不能让它挤占另一场评测的卡。
        from omnigibson.action_primitives import curobo
        from curobo.types.base import TensorDeviceType
        from curobo.wrap.reacher.evaluator import TrajEvaluatorConfig
        import omnigibson as og
        import torch

        device = torch.device("cuda", self._adapter._gpu_id)
        robot = self._adapter.robot
        embodiment = curobo.CuRoboEmbodimentSelection
        initial_joints = self._initial_joints

        class LocalGenerator(curobo.CuRoboMotionGenerator):
            def update_obstacles(self, ignore_objects=None):
                if ignore_objects:
                    raise RuntimeError("禁止读取场景物体")

            def compute_trajectories(self, **kwargs):
                if kwargs.get("attached_obj") or not kwargs.get("skip_obstacle_update"):
                    raise RuntimeError("仅允许机器人本体规划")
                kwargs.update(is_local=True, initial_joint_pos=initial_joints())
                with torch.cuda.device(device):
                    return super().compute_trajectories(**kwargs)

        # 与固定的 CAP Harness 版本保持相同的底盘关节范围和可选躯干锁定。
        curobo.m.HOLONOMIC_BASE_PRISMATIC_JOINT_LIMIT = float(
            os.environ.get("CAP_HARNESS_BEHAVIOR_BASE_LIMIT_M", BASE_PRISMATIC_LIMIT_M)
        )
        paths = None
        if self._lock_torso:
            paths = dict(robot.curobo_path)
            names = list(robot.joints)
            joints = [names[int(i)] for i in robot.trunk_control_idx.tolist()]
            cache = Path(os.environ["OMNIGIBSON_APPDATA_PATH"]) / "cap-harness-curobo"
            paths[embodiment.ARM] = str(locked_torso_config(paths[embodiment.ARM], cache, joints))

        with torch.cuda.device(device):
            # 该版本的时间步张量也默认放在 cuda:0。沿用仿真步长和默认上限，
            # 构建运动模型时会按各运动链的实际自由度填充速度变化约束。
            evaluator = TrajEvaluatorConfig.from_basic(
                dof=len(robot.joints),
                min_dt=og.sim.get_sim_step_dt(),
                tensor_args=TensorDeviceType(device=device),
            )
            self._generator = LocalGenerator(
                robot=robot,
                device=str(device),
                motion_cfg_kwargs={"traj_evaluator_config": evaluator},
                robot_cfg_path=paths,
                batch_size=self._batch_size,
                use_cuda_graph=self._use_cuda_graph,
                collision_activation_distance=COLLISION_ACTIVATION_DISTANCE_M,
            )
        self._embodiment = embodiment
        return self._generator, embodiment
