"""视觉程序不在动作中途运行单独诊断。"""

from roz.checks.schema import Disposition, Rule

DIAGNOSTICS = frozenset({"check", "check_collision", "check_grasp", "check_place"})
RULE = Rule(
    "NOT_CHECKED",
    "程序内",
    "视觉诊断",
    ("visual_execution", "requested"),
    "视觉程序请求独立诊断",
    "SKIP_DIAGNOSTIC",
    Disposition.CONTINUE,
    "请在程序结束后按画面需要单独调用诊断",
    operations=DIAGNOSTICS,
)


def coverage(visual_execution, name):
    if type(visual_execution) is not bool:
        raise ValueError("缺少执行模式")
    if visual_execution and name in DIAGNOSTICS:
        return RULE.event(tool=name)
    return None
