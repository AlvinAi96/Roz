"""旧路径兼容，实际实现见 roz.functions.geometry.held_projection。"""
import sys
from roz.functions.geometry import held_projection

sys.modules[__name__] = held_projection
