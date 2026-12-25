"""区分单次越权请求和整个会话的配置冲突。"""

from ..schema import Disposition, Rule

DENIED = Rule(
    "ACCESS_DENIED",
    "请求前",
    "操作白名单",
    ("allowed", "requested"),
    "请求未获本会话授权",
    "REJECT_REQUEST",
    Disposition.CONTINUE,
    "从当前允许的操作中重新选择",
    ("available",),
)
CONFLICT = Rule(
    "ACCESS_CONFIG_CONFLICT",
    "启动",
    "权限与配置",
    ("authorization",),
    "评测权限冲突或必需检查不可用",
    "BLOCK_START",
    Disposition.PAUSE,
)


class AccessConflict(ValueError):
    def __init__(self, reason):
        self.event = CONFLICT.event(reason=reason)
        super().__init__(f"{CONFLICT.code}: {reason}")


class Denied(ValueError):
    def __init__(self, event):
        self.event = event
        super().__init__("操作未开放")


def denied(requested, allowed):
    if not isinstance(requested, str) or requested not in allowed:
        return DENIED.event(available=sorted(allowed))
    return None
