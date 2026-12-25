from .checks.protocol import RULE
from roz.benchmarks import load, program_tool

SUPPORTED = ("observe", "pixels", "box", "left", "right", "base", "torso")
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm", "mobile_base", "torso"),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("has_observation", "program"),
)
TOOL = program_tool("测量当前画面或执行单个移动操作并返回观测。")
BASE = PROFILE.instructions()


def parse_program(name, args):
    return PROFILE.program(name, args, initial={})
