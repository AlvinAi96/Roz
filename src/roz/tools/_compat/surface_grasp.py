"""旧路径兼容，实际实现见 roz.tools.planning.single.surface_grasp。"""
import sys
from roz.tools.planning.single import surface_grasp

sys.modules[__name__] = surface_grasp
