"""旧路径兼容，实际实现见 roz.tools.planning.common.obstacles。"""
import sys
from roz.tools.planning.common import obstacles

sys.modules[__name__] = obstacles
