"""旧路径兼容，实际实现见 roz.functions.geometry.placement_view。"""
import sys
from roz.functions.geometry import placement_view

sys.modules[__name__] = placement_view
