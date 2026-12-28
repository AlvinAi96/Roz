from roz.runtime.policy import Interface, Operations
from .checks.descent import RULE as DESCENT
from .checks.tracking import RULE
from .checks.wrist import FINGERS, RULE as WRIST
from roz.benchmarks import load
from roz.settings import run_config

LIMITS = run_config("robotwin")["limits"]
SUPPORTED = (
    "look",
    "measure",
    "measure_rim",
    "inspect",
    "preview",
    "move",
    "release",
    "open",
    "shift",
    "place",
    "trial",
    "carry",
    "deposit",
    "compare",
    "alignment",
    "finish",
)
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm",),
    supported=SUPPORTED,
    private=(RULE, DESCENT, WRIST, FINGERS),
    sources=(
        "steps",
        "remaining",
        "reserve",
        "arm",
        "error_mm",
        "error_deg",
        "executed_steps",
        "clearance_mm",
        "drop_mm",
        "waypoint",
        "wrist_xyz",
        "via_xyz",
    ),
)
# 机器人内部指令的字段。对模型的函数声明统一由 runtime.policy 生成。
FIELDS = {
    "op",
    "left",
    "right",
    "candidates",
    "queries",
    "item",
    "goal",
    "side",
    "point",
    "giver",
    "pixels",
}
NESTED = {"candidates": {"left", "right"}, "queries": {"label", "pixel"}}


def validate(name, args):
    if name != "dual" or not isinstance(args, dict) or args.keys() - FIELDS:
        raise ValueError
    op = args.get("op")
    PROFILE.require(op)
    if "side" in args and args["side"] not in (*PROFILE.arms, "both"):
        raise ValueError
    if "giver" in args and args["giver"] not in PROFILE.arms:
        raise ValueError
    # 预检和测量中的嵌套对象也必须遵守外层工具公布的字段。
    for key, fields in NESTED.items():
        items = args.get(key, [])
        if not isinstance(items, list) or any(
            not isinstance(item, dict) or item.keys() - fields for item in items
        ):
            raise ValueError("候选或测量参数无效")
    return op


def prepare(op, goal, command):
    key = validate("dual", op)
    if key == "finish" and command != "finish":
        raise ValueError
    if command == "batch" and key not in QUERIES:
        raise ValueError
    return "dual", op


def stop(data):
    return any(
        key in data for key in ("incident", "rejected", "release_blocked", "error", "tracking_stop")
    )


QUERIES = (
    frozenset({"measure", "measure_rim", "preview", "inspect", "compare", "alignment"})
    & PROFILE.operations
)
INTERFACE = Interface(
    profile=PROFILE,
    batch=QUERIES,
    limit=LIMITS["calls"],
    control=Operations(prepare=prepare, observe={"op": "look"}, stop=stop, finish={"op": "finish"}),
)
