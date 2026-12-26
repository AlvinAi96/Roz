"""Aloha 双臂试跑。只初始化 qpos 所需的时间参数化器，不调用专家规划。"""

import copy
import gc
import importlib
import json
import re
from pathlib import Path
from unittest.mock import patch

import yaml


def task_names(root=Path(".")):
    """只接纳基准清单中有公开指令和同名环境的任务。枚举不加载仿真。"""
    config = root / "env_cfg/task_config/_eval_step_limit.yml"
    tasks = yaml.safe_load(config.read_text())
    if not isinstance(tasks, dict):
        raise ValueError("无效的 RoboTwin 任务清单")
    return tuple(
        sorted(
            name
            for name in tasks
            if isinstance(name, str)
            and re.fullmatch(r"[a-z][a-z0-9_]*", name)
            and (root / "description/task_instruction" / (name + ".json")).is_file()
            and (root / "envs" / (name + ".py")).is_file()
        )
    )


def validate_task(task):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", task) or task not in task_names():
        raise ValueError(task)


def instruction(task):
    """只读取官方任务原句。缺失时终止，不拼接动作策略或额外位置条件。"""
    validate_task(task)
    data = json.loads(Path("description/task_instruction", task + ".json").read_text())
    text = data["full_description"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("缺少任务原句")
    return text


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


class UnstableSetup(RuntimeError):
    """仅表示原生 setup_demo 拒绝初态，执行阶段不可重试。"""


def first_stable(task, seed, skipped):
    """按种子顺序选择首个有效初态，保留所有跳过原因。"""
    for candidate in range(seed, seed + 50):
        try:
            return start(task, candidate), candidate
        except UnstableSetup as error:
            skipped.append({"seed": candidate, "reason": str(error)})
            print(f"跳过不稳定初态 seed={candidate}: {error}", flush=True)
        # 异常栈释放后回收场景和渲染资源。
        gc.collect()
    raise RuntimeError("连续 50 个初态不稳定，停止评测")


def start(task, seed):
    validate_task(task)
    from envs.robot.robot import Robot
    from envs.utils.create_actor import UnStableError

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
        try:
            env.setup_demo(**config)
        except UnStableError as error:
            env.close_env()
            raise UnstableSetup(str(error)) from error
    env._roz_head = next(
        c
        for c in config["left_embodiment_config"]["static_camera_list"]
        if c["name"] == "head_camera"
    )
    if getattr(env, "random_head_camera_dis", 0):
        raise ValueError("头部相机必须完成固定标定")
    return env


def make_control(robot):
    """仅向控制器提供 URDF 和编码器反馈，末位是夹爪指令，不代表抓持成功。"""
    import numpy as np
    from .control import Control, SIDES
    from roz.robots.aloha import AlohaArm

    def read(side):
        values = np.asarray(getattr(robot, f"get_{side}_arm_real_jointState")(), dtype=float)
        if values.shape != (7,) or not np.isfinite(values).all():
            raise ValueError("关节反馈无效")
        return values

    return Control({s: AlohaArm(robot, s) for s in SIDES}, read)


class RobotPort:
    """在线工具只接收本体控制、彩色图、测距输入及宿主的停止通知。"""

    def __init__(self, env):
        self.control = make_control(env.robot)
        self._env = env

    @property
    def steps(self):
        return self._env.take_action_cnt

    @property
    def remaining_steps(self):
        return max(0, int(self._env.step_lim - self.steps))

    def capture(self):
        camera = self._env.get_obs()["observation"]["head_camera"]
        import numpy as np

        mount = self._env._roz_head
        forward, left = [np.asarray(mount[k], float) for k in ("forward", "left")]
        forward /= np.linalg.norm(forward)
        left /= np.linalg.norm(left)
        rot = np.stack((-left, -np.cross(forward, left), forward))
        ext = np.column_stack((rot, -rot @ mount["position"]))
        return dict(
            rgb=camera["rgb"],
            depth=camera["depth"],
            intrinsic_cv=camera["intrinsic_cv"],
            extrinsic_cv=ext,
        )

    def submit(self, action):
        # 上游在每个物理步检查成功并提前返回。执行期间禁用该分支。
        env = self._env
        # 官方触碰类裁判在接触瞬间锁存结果。用独立副本记录，不改变环境停止标志。
        judge = (
            copy.copy(env)
            if type(env).__name__ in ("click_bell", "click_alarmclock", "press_stapler")
            else None
        )

        def record_only():
            if judge is not None and not getattr(env, "_roz_contact_record", False):
                if judge.check_success():
                    env._roz_contact_record = True
            return False

        with patch.object(env, "check_success", new=record_only):
            self._env.take_action(action, action_type="qpos")
        return self.steps >= self._env.step_lim


def score_final(env, decision):
    """模型结束后才读原生终态。预算耗尽由宿主明确记录。"""
    if decision not in ("model_finish", "model_return", "step_limit"):
        raise ValueError("模型尚未结束")
    return "PASS" if env.check_success() or getattr(env, "_roz_contact_record", False) else "FAIL"
