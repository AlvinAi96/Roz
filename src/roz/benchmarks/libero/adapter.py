"""登记 Panda 的单项操作。模型指令、程序语法和调用次数由公共策略管理。"""

from dataclasses import replace

from roz.benchmarks import load
from roz.runtime.policy import Interface, Operations
from . import control as control
from .catalog import CATALOG, tool_catalog as describe_tools
from roz.settings import run_config
from roz.skills import robot_skill

from .checks.coverage import RULE, DIAGNOSTICS
from .prompts import guide
from .queries import PLAN_TOOLS, QUERIES

LIMITS = run_config("libero")["limits"]
SUPPORTED = {item["name"] for item in CATALOG} | {"run_vla"}
PROFILE = load(
    __file__,
    arms=("panda",),
    capabilities=("joint_control",),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "visual_execution"),
    diagnostics=DIAGNOSTICS,
)


def enabled_tools(access):
    """目录、受限程序和模型使用同一授权集合。默认不开放经验或宿主记账。"""
    allowed = set(PROFILE.operations)
    if not access.get("trusted_code"):
        allowed.discard("record_model_call")
    if not access.get("task_prior"):
        allowed.difference_update({"search_experience", "save_experience"})
    if access.get("privileged") or access.get("sensors", "rgbd") != "rgbd":
        allowed.difference_update(
            {
                "propose_relative_placement",
                "adjust_view",
                "translate_visible",
                "prepare_grasp",
                "propose_contact_alignment",
            }
        )
    return allowed


def session_tools(access, *, vla, learned):
    enabled = enabled_tools(access)
    if not vla:
        enabled.discard("run_vla")
    if not learned:
        enabled.discard("execute_learned_policy")
    return enabled


# 动作由实现分类，不能靠修改工具分组把它变成可批量的查询。
ACTIONS = frozenset(
    item["name"]
    for item in CATALOG
    if item["category"] in {"control", "execution_control", "learned_policy"}
) | {"run_vla"}


def tool_catalog(access):
    return describe_tools(access, enabled_tools(access))


def run_session(root, **kwargs):
    from .policy import run

    return run(root, **kwargs)


def stop(result):
    return bool(
        result.get("incident")
        or result.get("error")
        or result.get("status") in ("FAIL", "ERROR", "PARTIAL", "BLOCKED", "UNKNOWN")
    )


def interface(access, *, vla=False, learned=False):
    """注册时收窄工具清单，宿主执行前再按真实权限核对。"""
    enabled = frozenset(session_tools(access, vla=vla, learned=learned))
    skill = (
        PROFILE.skill
        if not PROFILE.checks.unavailable and SUPPORTED - enabled <= OPTIONAL
        else robot_skill()
    )
    profile = replace(PROFILE, operations=enabled, skill=skill + "\n" + guide(enabled))
    queries = QUERIES & enabled
    observe = {"op": "observe"}

    def prepare(op, goal, command):
        if not isinstance(op, dict) or (command == "observe" and op != observe):
            raise ValueError
        name = op.get("op")
        profile.require(name)
        if command == "batch" and name not in queries:
            raise ValueError
        args = {key: value for key, value in op.items() if key != "op"}
        if any(not isinstance(k, str) or not k.isidentifier() or k.startswith("_") for k in args):
            raise ValueError
        if "command" in args and name != "gripper":
            raise ValueError
        if name in PLAN_TOOLS and type(args.get("include_waypoints", False)) is not bool:
            raise ValueError
        return name, {"arguments": args, "program": command == "execute"}

    return Interface(
        profile=profile,
        control=Operations(prepare=prepare, observe=observe, stop=stop),
        batch=queries,
        limit=LIMITS["calls"],
    )


OPTIONAL = frozenset(
    {
        "record_model_call",
        "search_experience",
        "save_experience",
        "run_vla",
        "execute_learned_policy",
    }
)
INTERFACE = interface({})
