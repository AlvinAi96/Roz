from roz.runtime.policy import Interface, Operations, json_operation
from .checks.scene import RULE
from roz.benchmarks import load
from roz.settings import run_config
from roz.tools.planning.multi.preview import check_candidates

LIMITS = run_config("robodojo")["limits"]
SUPPORTED = ("observe", "measure", "preview", "left", "right", "left_grip", "right_grip", "hold")
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm",),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "index", "seed", "envs", "count", "seeds", "layout"),
)


def parse_program(name, args):
    op = PROFILE.program(name, args, initial=[])
    if "preview" in op:
        if len(op) != 1:
            raise ValueError("预检须单独使用")
        check_candidates(op["preview"])
        for candidate in op["preview"]:
            if not candidate.keys() & {"left", "right"}:
                raise ValueError("需要手臂目标")
            for key in candidate:
                PROFILE.require(key)
                if key not in ("left", "right", "left_grip", "right_grip"):
                    raise ValueError("预检只接受手臂和夹爪目标")
    return op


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


QUERIES = frozenset({"measure", "preview"}) & PROFILE.operations
INTERFACE = Interface(
    profile=PROFILE,
    batch=QUERIES,
    limit=LIMITS["calls"],
    control=Operations(
        prepare=json_operation(PROFILE, [], QUERIES, simultaneous=True),
        observe=[],
        stop=stop,
        display_fields=frozenset({"home", "state", "fingers_m"}),
        observation_fields=frozenset({"home"}),
    ),
    no_motion=no_motion,
)
