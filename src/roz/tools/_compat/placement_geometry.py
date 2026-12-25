"""旧路径兼容，实际实现见 roz.tools.planning.common.placement_geometry。"""
import sys
from roz.tools.planning.common import placement_geometry

sys.modules[__name__] = placement_geometry
