"""Aloha 双臂试跑。只初始化 qpos 所需的时间参数化器，不调用专家规划。"""

import importlib
from pathlib import Path
from unittest.mock import patch

import yaml

TASKS = {
    "grab_roller": "Grab the roller at both ends with both arms and lift it up.",
    "lift_pot": "Lift the pot by its two handles with both arms, keeping it level.",
    "pick_dual_bottles": "Pick both bottles, one per arm, lift and bring them together towards the front center.",
    "click_bell": "Press the bell with the gripper on the same side.",
}


def joint_planners(robot, scene):
    from envs.robot.planner import MplibPlanner

    for side in ("left", "right"):
        params = [
            getattr(robot, side + "_" + part)
            for part in (
                "urdf_path",
                "srdf_path",
                "move_group",
                "entity_origion_pose",
                "entity",
                "planner_type",
            )
        ]
        setattr(robot, side + "_mplib_planner", MplibPlanner(*params, scene))

    robot.communication_flag = False
    robot.left_planner = robot.left_mplib_planner
    robot.right_planner = robot.right_mplib_planner


def start(task, seed):
    if task not in TASKS:
        raise ValueError(task)
    from envs.robot.robot import Robot

    config = yaml.safe_load(Path("env_cfg/task_config/demo_clean.yml").read_text())
    config["data_type"]["depth"] = True
    config.update(
        task_name=task,
        eval_mode=True,
        seed=seed,
        dual_arm_embodied=True,
        save_data=False,
        eval_video_log=False,
        need_plan=False,
    )
    root = Path("assets/embodiments/aloha-agilex")
    for side in ("left", "right"):
        config[side + "_robot_file"] = str(root)
        config[side + "_embodiment_config"] = yaml.safe_load((root / "config.yml").read_text())
    env = getattr(importlib.import_module("envs." + task), task)()
    # 本机 OIDN 在多卡渲染时触发非法地址。保留 RT，关闭降噪。
    from sapien import render

    setup_scene = env.setup_scene

    def setup_rt(**kwargs):
        setup_scene(**kwargs)
        render.set_ray_tracing_denoiser("none")

    env.setup_scene = setup_rt
    with patch.object(Robot, "set_planner", joint_planners):
        env.setup_demo(**config)
    return env
