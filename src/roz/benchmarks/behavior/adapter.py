from roz.runtime.policy import Interface, Operations, json_operation
from .checks.protocol import RULE
from roz.benchmarks import load
from roz.settings import run_config

LIMITS = run_config("behavior")["limits"]
SUPPORTED = ("observe", "pixels", "box", "left", "right", "base", "torso")
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm", "mobile_base", "torso"),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("has_observation", "program"),
)


def parse_program(name, args):
    return PROFILE.program(name, args, initial={})


QUERIES = frozenset({"pixels", "box"}) & PROFILE.operations
INTERFACE = Interface(
    profile=PROFILE,
    batch=QUERIES,
    limit=LIMITS["calls"],
    control=Operations(
        prepare=json_operation(PROFILE, {}, QUERIES),
        observe={},
        stop=lambda data: data.get("accepted") is False,
        display_fields=frozenset({"base", "torso", "left", "right"}),
    ),
)
