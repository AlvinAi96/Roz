"""按需加载环境，列目录时无需安装或启动仿真器。"""

from dataclasses import asdict, dataclass
from functools import lru_cache
import re


@dataclass(frozen=True)
class Profile:
    name: str
    task: str
    robot: str
    controller: str
    gripper: str = "PandaGripper"

    @property
    def scene_family(self):
        # Controller and embodiment changes are not independent object layouts.
        return "robosuite/" + self.task


PROFILES = {}
for task in ("Lift", "Stack"):
    for robot in ("Panda", "UR5e"):
        for controller in ("OSC_POSE", "JOINT_POSITION"):
            parts = ["robosuite"]
            if robot != "Panda":
                parts.append(robot.lower())
            parts.append(task.lower())
            if controller == "JOINT_POSITION":
                parts.append("joint")
            name = "-".join(parts)
            PROFILES[name] = Profile(name, task, robot, controller)

LIBERO_TASKS = {
    "libero-tomato": {
        "task": "libero_object/pick_up_the_tomato_sauce_and_place_it_in_the_basket",
        "robot": "OnTheGroundPanda",
        "controller": "OSC_POSE",
        "gripper": "PandaGripper",
    }
}
for name, task in {
    "libero-swap-can": "libero_object_swap/pick_up_the_alphabet_soup_and_place_it_in_the_basket",
    "libero-salad-dressing": "libero_object/pick_up_the_salad_dressing_and_place_it_in_the_basket",
    "libero-alphabet-soup": "libero_object/pick_up_the_alphabet_soup_and_place_it_in_the_basket",
    "libero-butter": "libero_object/pick_up_the_butter_and_place_it_in_the_basket",
    "libero-bowl-plate": "libero_spatial/pick_up_the_black_bowl_next_to_the_plate_and_place_it_on_the_plate",
    "libero-bowl-ramekin": "libero_spatial/pick_up_the_black_bowl_on_the_ramekin_and_place_it_on_the_plate",
    "libero-wine-rack": "libero_goal/put_the_wine_bottle_on_the_rack",
    "libero-middle-drawer": "libero_goal/open_the_middle_drawer_of_the_cabinet",
    "libero-stove": "libero_goal/turn_on_the_stove",
    "libero-two-groceries": "libero_10_task/LIVING_ROOM_SCENE2_put_both_the_cream_cheese_box_and_the_butter_in_the_basket",
    "libero-mug-microwave": "libero_10_task/KITCHEN_SCENE6_put_the_yellow_and_white_mug_in_the_microwave_and_close_it",
}.items():
    LIBERO_TASKS[name] = {
        "task": task,
        "robot": "Panda (task-configured mounting)",
        "controller": "OSC_POSE",
        "gripper": "PandaGripper",
    }
# 任务编号按上游发布的套件清单，不能用普通 object 套件代替 swap。
LIBERO_TASKS["libero-swap-can"].update(task_id=0, benchmark="libero_object_swap")
LIBERO_TASKS["libero-swap-can-joint"] = {
    **LIBERO_TASKS["libero-swap-can"],
    "controller": "JOINT_POSITION",
}
BACKENDS = ("tabletop", *PROFILES, *LIBERO_TASKS)
FAMILIES = {
    "tabletop": "contract_fixture/tabletop/lift",
    **{name: profile.scene_family for name, profile in PROFILES.items()},
    **{name: "LIBERO-PRO/" + profile["task"] for name, profile in LIBERO_TASKS.items()},
}


@lru_cache(maxsize=4)
def _task_map(path):
    """读上游公开任务表，无需导入 LIBERO 或启动模拟器。"""
    import ast

    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(name, ast.Name) and name.id == "libero_task_map" for name in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("LIBERO 安装缺少公开任务清单")


def libero_profile(name):
    """固定的历史别名或由上游套件、任务编号、控制器定位任务。"""
    if not isinstance(name, str):
        return None
    if name in LIBERO_TASKS:
        return LIBERO_TASKS[name]
    match = re.fullmatch(r"libero-task:(libero_[a-z0-9_]+):(0|[1-9][0-9]?):(osc|joint)", name)
    if not match:
        return None
    from roz.envs.libero_pro import package_root

    suite, number, controller = match.groups()
    number = int(number)
    root = package_root()
    tasks = _task_map(root / "benchmark/libero_suite_task_map.py").get(suite, [])
    if number >= len(tasks):
        raise ValueError("上游任务清单中没有对应的 LIBERO 套件或任务编号")
    name = tasks[number]
    if (
        not (root / "bddl_files" / suite / (name + ".bddl")).is_file()
        or not (root / "init_files" / suite / (name + ".pruned_init")).is_file()
    ):
        raise ValueError("本地 LIBERO 缺少对应任务或发布初态文件")
    return {
        "task": f"{suite}/{name}",
        "benchmark": suite,
        "task_id": number,
        "robot": "Panda (task-configured mounting)",
        "gripper": "PandaGripper",
        "controller": {"osc": "OSC_POSE", "joint": "JOINT_POSITION"}[controller],
    }


def scene_family(name):
    if name in FAMILIES:
        return FAMILIES[name]
    profile = libero_profile(name)
    return "LIBERO-PRO/" + profile["task"] if profile else None


def catalog():
    return [
        {
            "name": "tabletop",
            "task": "synthetic lift",
            "robot": "synthetic point gripper",
            "physics": False,
        },
        *[
            {
                **asdict(profile),
                "scene_family": profile.scene_family,
                "physics": True,
                "suite": "Robosuite 1.4",
                "measurement_access": "RGB-D and explicitly privileged simulator checks",
            }
            for profile in PROFILES.values()
        ],
        *[
            {
                "name": name,
                **profile,
                "suite": "LIBERO-PRO",
                "physics": True,
                "canonical_initial_states": 50,
                "measurement_access": "RGB-D and explicitly privileged task/object/region checks",
            }
            for name, profile in LIBERO_TASKS.items()
        ],
    ]
