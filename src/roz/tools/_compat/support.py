"""旧路径兼容，实际实现见 roz.functions.geometry.support。"""
import sys
from roz.functions.geometry import support

sys.modules[__name__] = support
