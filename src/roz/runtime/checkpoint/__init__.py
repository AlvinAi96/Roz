"""会话存档与独立调试分支。仿真状态仅供宿主恢复。"""

from .session import Checkpoints, close

__all__ = ["Checkpoints", "close"]
