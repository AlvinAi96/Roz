"""旧路径兼容，实际实现见 roz.functions.geometry.view_projection。"""
import sys
from roz.functions.geometry import view_projection

sys.modules[__name__] = view_projection
