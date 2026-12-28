"""声明本地程序的工具权限，按模式组合会话命令。"""

from .checks.coverage import RULE, DIAGNOSTICS, coverage
from roz.benchmarks import load
from roz.runtime.policy import Interface, SessionTools
from roz.runtime.segments.catalog import CATALOG
from .prompts import SDK, SIGNATURES, protocol
from .queries import QUERIES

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


def session_commands(selected, batch):
    commands = ["observe", "context", "plan", "execute", "checkpoint", "restore", "finish"]
    if selected != "code_only":
        commands.append("tool")
        if batch:
            commands.append("batch")
        if "inspect_candidate" in batch:
            commands.append("compare_candidates")
    return (
        commands,
        "使用本轮声明的传感器与操作接口控制仿真。",
        protocol(selected, batch=bool(batch)),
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


def direct_tools(access):
    """即使配置把动作误列为感知，仍由实现侧的分类拒绝。"""
    allowed = enabled_tools(access)
    return {
        item["name"]
        for item in CATALOG
        if item["name"] in allowed and item["category"] in DIRECT_CATEGORIES
    }


DIRECT_CATEGORIES = frozenset(
    {
        "perception_measurement",
        "state_result_check",
        "planning",
        "manipulation_motion_planning",
        "session_control",
        "task_memory",
        "experience_memory",
    }
)


def session_tools(access, *, vla, learned):
    enabled = enabled_tools(access)
    if not vla:
        enabled.discard("run_vla")
    if not learned:
        enabled.discard("execute_learned_policy")
    return enabled


def instructions(enabled, selected="hybrid"):
    """完整示例仅用于具备对应能力的会话。缺能力时保留协议和可用工具名。"""
    from roz.skills import robot_skill

    sdk = protocol(selected, batch=bool(QUERIES & enabled))
    required = SUPPORTED - {
        "record_model_call",
        "search_experience",
        "save_experience",
        "run_vla",
        "execute_learned_policy",
    }
    if PROFILE.checks.unavailable or not required <= enabled:
        return "\n".join((robot_skill(), sdk, PROFILE.listing(enabled)))
    # 保留相同的本体与观测说明。交替使用两种入口的长示例只在 hybrid 中提供。
    reference = SDK if selected == "hybrid" else "\n".join((sdk, SIGNATURES))
    if "execute_learned_policy" in enabled:
        reference += "\n可用 execute_learned_policy(policy_id,instruction,goal,gripper,max_steps,tolerance)。"
    return PROFILE.instructions(enabled) + "\n" + reference


def run_session(root, **kwargs):
    from .policy import run

    return run(root, **kwargs)


INTERFACE = Interface(
    profile=PROFILE,
    batch=QUERIES & PROFILE.operations,
    control=SessionTools(
        commands=session_commands,
        enabled_tools=enabled_tools,
        session_tools=session_tools,
        preflight=coverage,
        run_session=run_session,
    ),
)
