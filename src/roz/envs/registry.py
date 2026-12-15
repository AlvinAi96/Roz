"""按需加载环境，列目录时无需安装或启动仿真器。"""

from dataclasses import asdict, dataclass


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
