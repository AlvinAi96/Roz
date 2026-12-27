from roz.runtime.policy import Interface, json_operation
from .checks.scene import RULE
from roz.benchmarks import load
from roz.settings import run_config

LIMITS = run_config("robodojo")["limits"]
SUPPORTED = ("observe", "measure", "left", "right", "left_grip", "right_grip", "hold")
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm",),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "index", "seed", "envs", "count", "seeds", "layout"),
)


def parse_program(name, args):
    return PROFILE.program(name, args, initial=[])


def stop(data):
    feedback = data.get("feedback")
    return bool(feedback and feedback.get("status") != "complete")


def no_motion(receipt):
    """控制器明确拒绝整段路径，且没有执行任何控制步。"""
    feedback = receipt.get("feedback")
    return (
        isinstance(feedback, dict)
        and feedback.get("status") in ("plan_rejected", "path_rejected")
        and type(feedback.get("executed")) is int
        and feedback["executed"] == 0
    )


QUERIES = frozenset({"measure"}) & PROFILE.operations
INTERFACE = Interface(
    PROFILE,
    json_operation(PROFILE, [], QUERIES, simultaneous=True),
    [],
    QUERIES,
    stop,
    LIMITS["calls"],
    no_motion=no_motion,
    display_fields=frozenset({"home", "state", "fingers_m"}),
    observation_fields=frozenset({"home"}),
)
