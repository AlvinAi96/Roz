"""从上游公开清单定位任务、初态和控制器。布局编号只给评测端。"""

from functools import lru_cache
import json
from pathlib import Path
import re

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


def profile(name):
    """按配置别名或上游套件、任务编号和控制器定位任务。"""
    if not isinstance(name, str):
        return None
    if name in LIBERO_TASKS:
        return LIBERO_TASKS[name]
    match = re.fullmatch(r"libero-task:(libero_[a-z0-9_]+):(0|[1-9][0-9]?):(osc|joint)", name)
    if not match:
        return None
    from .backend import package_root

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


def check_scenario(meta, path):
    # 直接创建会话的早期开发记录未写 provenance.json。只有独立场景文件明确给出
    # 与注册表一致的任务、控制器和初态时才采纳，缺失仍按未知布局处理。
    task = profile(meta.get("backend"))
    scenario = Path(path).parent / "private/scenario.json"
    if task and scenario.is_file():
        saved = json.loads(scenario.read_text())
        if (
            saved.get("suite") != "LIBERO-PRO"
            or saved.get("task") != task.get("task")
            or ("controller" in saved and saved["controller"] != task.get("controller"))
        ):
            raise ValueError("私有场景与环境登记不符")
        seed = saved.get("initial_state_index")
        if seed is not None and ("controller" in saved or "seed" in meta):
            if (
                type(seed) is not int
                or not 0 <= seed < 50
                or ("seed" in meta and meta["seed"] != seed)
            ):
                raise ValueError("私有场景初态与运行记录不一致")
            meta["seed"] = seed


def catalog():
    return [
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
