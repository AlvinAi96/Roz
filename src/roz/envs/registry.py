"""按需加载环境，列目录时无需安装或启动仿真器。"""

from dataclasses import asdict, dataclass
from roz.benchmarks.libero import tasks as libero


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

# 这里只登记实现了本地 Backend 协议的环境。独立仿真进程通过各自的 adapter 启动。
BACKENDS = ("tabletop", *PROFILES, *libero.LIBERO_TASKS)
FAMILIES = {
    "tabletop": "contract_fixture/tabletop/lift",
    **{name: profile.scene_family for name, profile in PROFILES.items()},
}


def task_profile(name):
    return libero.profile(name)


def segment_interface(backend):
    """桌面示例和 Robosuite 使用同一组程序工具。新环境可显式声明另一已注册接口。"""
    from roz.benchmarks import interface_for

    interface = interface_for(backend.segment_suite)
    if not callable(getattr(interface, "run_session", None)):
        raise ValueError("此适配器不支持本地分段控制")
    return interface


def registered(name):
    return isinstance(name, str) and (name in BACKENDS or task_profile(name) is not None)


def check_seed(name, seed):
    if type(seed) is not int or seed < 0:
        raise ValueError("初态编号须为非负整数")
    if public_name(name) == "libero" and seed >= 50:
        raise ValueError("LIBERO 初态编号的范围为 0 到 49")


def controller_for(name):
    if name in PROFILES:
        return PROFILES[name].controller
    return (task_profile(name) or {}).get("controller")


def public_name(name):
    """向模型隐藏包含任务名和初态的后端编号。此处不读取任务内容。"""
    if name.startswith("libero-"):
        return "libero"
    if name.startswith("robosuite-"):
        return "robosuite"
    return name


def supports_vla(name):
    return public_name(name) == "libero"


def scene_family(name):
    if name in FAMILIES:
        return FAMILIES[name]
    profile = task_profile(name)
    return "LIBERO-PRO/" + profile["task"] if profile else None


def check_scenario(meta, path):
    libero.check_scenario(meta, path)


def packages_for(backend):
    common = {"numpy", "mujoco", "robosuite"}
    if public_name(backend) == "libero":
        return common | {"libero", "bddl"}
    return common if public_name(backend) == "robosuite" else set()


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
        *libero.catalog(),
    ]
