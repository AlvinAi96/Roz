"""只有成功取得首帧后才能请求操作。"""

from roz.checks.schema import Disposition, Rule

RULE = Rule(
    "OBSERVE_FIRST",
    "请求前",
    "robot.program",
    ("has_observation", "program"),
    "没有观测时请求非空操作",
    "REJECT_REQUEST",
    Disposition.CONTINUE,
    "先用 observe 获取当前画面",
)


def first_observation(has_observation, program):
    if type(has_observation) is not bool or not isinstance(program, dict):
        raise ValueError("无效的观察历史或请求")
    if not has_observation and program:
        return RULE.event()
    return None
