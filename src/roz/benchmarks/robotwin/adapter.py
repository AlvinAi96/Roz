from roz.runtime.policy import Interface
from .checks.tracking import RULE
from roz.benchmarks import load

SUPPORTED = (
    "look",
    "measure",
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
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "arm", "error_mm", "error_deg", "executed_steps"),
)
TOOL = {
    "type": "function",
    "name": "dual",
    "description": "Observe, measure head-camera pixels, move two arms, or finish.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "op": {
                "type": "string",
                "enum": [op for _, ops in PROFILE.groups for op in ops],
            },
            "left": {"type": "array", "items": {"type": "number"}},
            "right": {"type": "array", "items": {"type": "number"}},
            "candidates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        s: {"type": "array", "items": {"type": "number"}} for s in ("left", "right")
                    },
                    "additionalProperties": False,
                },
            },
            "queries": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "label": {"type": "string"},
                        "pixel": {"type": "array", "items": {"type": "integer"}},
                    },
                    "additionalProperties": False,
                },
            },
            "item": {"type": "integer"},
            "goal": {"type": "integer"},
            "side": {"type": "string", "enum": ["left", "right", "both"]},
            "point": {"type": "array", "items": {"type": "number"}},
            "giver": {"type": "string", "enum": ["left", "right"]},
            "pixels": {
                "type": "array",
                "items": {"type": "array", "items": {"type": "integer"}},
            },
        },
        "required": ["op"],
        "additionalProperties": False,
    },
}
BASE = PROFILE.instructions()


def validate(name, args):
    if (
        name != TOOL["name"]
        or not isinstance(args, dict)
        or args.keys() - TOOL["inputSchema"]["properties"].keys()
    ):
        raise ValueError
    op = args.get("op")
    PROFILE.require(op)
    if "side" in args and args["side"] not in (*PROFILE.arms, "both"):
        raise ValueError
    if "giver" in args and args["giver"] not in PROFILE.arms:
        raise ValueError
    # 预检和测量中的嵌套对象也必须遵守外层工具公布的字段。
    for key in ("candidates", "queries"):
        items = args.get(key, [])
        fields = TOOL["inputSchema"]["properties"][key]["items"]["properties"]
        if not isinstance(items, list) or any(
            not isinstance(item, dict) or item.keys() - fields.keys() for item in items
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


QUERIES = frozenset({"measure", "preview", "inspect", "compare", "alignment"})
INTERFACE = Interface(PROFILE, prepare, {"op": "look"}, QUERIES, stop, 32, {"op": "finish"})
