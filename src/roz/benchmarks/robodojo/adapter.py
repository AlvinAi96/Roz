from .checks.scene import RULE
from roz.benchmarks import load, program_tool

SUPPORTED = ("observe", "measure", "left", "right", "left_grip", "right_grip", "hold")
PROFILE = load(
    __file__,
    arms=("left", "right"),
    capabilities=("dual_arm",),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "index", "seed", "envs", "count", "seeds", "layout"),
)
TOOL = program_tool("读取三路图像或执行一段双臂控制并返回新观测。")
BASE = PROFILE.instructions()


def parse_program(name, args):
    return PROFILE.program(name, args, initial=[])
