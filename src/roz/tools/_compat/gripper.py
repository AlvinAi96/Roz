"""旧路径兼容，实际实现见 roz.tools.action.single.gripper。"""
import sys
from roz.tools.action.single import gripper

sys.modules[__name__] = gripper
