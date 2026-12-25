"""断流不推断上一条动作是否执行，不自动重试。"""

from ..schema import Disposition, Rule

LOST = Rule(
    "STREAM_LOST",
    "模型收发",
    "在线会话",
    ("terminal_received", "call_id", "receipt"),
    "未收到回合终态时连接关闭",
    "PAUSE_TASK",
    Disposition.PAUSE,
)


def disconnected(terminal_received, call_id, receipt):
    if type(terminal_received) is not bool or type(receipt) is not bool:
        raise ValueError("缺少回合或回执状态")
    if not terminal_received:
        return LOST.event(call_id=call_id, receipt=receipt, replay=False)
    return None
