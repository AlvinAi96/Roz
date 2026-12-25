"""步数由执行器给出。模型调用和轨迹下发共用单调时钟截止时间。"""

from contextvars import ContextVar
import math
import time
from ..schema import Disposition, Rule, Paused

TOO_LONG = Rule(
    "REQUEST_TOO_LONG",
    "动作前",
    "可计步的整段请求",
    ("steps", "remaining", "reserve"),
    "请求步数大于扣除预留的可用步数",
    "REJECT_REQUEST",
    Disposition.CONTINUE,
    "缩短动作后再提交",
    ("available_steps",),
)
DEADLINE = Rule(
    "DEADLINE_REACHED",
    "请求和派发前",
    "回合时钟",
    ("seconds_remaining",),
    "剩余时间小于或等于零",
    "PAUSE_TASK",
    Disposition.PAUSE,
)
deadline = ContextVar("roz_model_deadline", default=None)


def check_time(seconds_remaining):
    if type(seconds_remaining) not in (int, float) or not math.isfinite(seconds_remaining):
        raise ValueError("时钟无效")
    if seconds_remaining <= 0:
        return DEADLINE.event(seconds_remaining=seconds_remaining)
    return None


def guard_deadline():
    """未进入模型回合的离线控制由各自预算管理。"""
    end = deadline.get()
    if end is not None:
        event = check_time(end - time.monotonic())
        if event:
            raise Paused(event)


def check_steps(steps, remaining, reserve=0):
    if any(type(n) is not int or n < 0 for n in (steps, remaining, reserve)):
        raise ValueError("步数必须是非负整数")
    available = max(0, remaining - reserve)
    if steps > available:
        return TOO_LONG.event(available_steps=available, requested=steps, reserve=reserve)
    return None
