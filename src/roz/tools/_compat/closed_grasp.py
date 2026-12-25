"""旧路径兼容，实际实现见 roz.tools.action.single.closed_grasp。"""
import sys
from roz.tools.action.single import closed_grasp

sys.modules[__name__] = closed_grasp
