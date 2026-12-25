"""旧路径兼容，实际实现见 roz.tools.planning.common.relative_placement。"""
import sys
from roz.tools.planning.common import relative_placement

sys.modules[__name__] = relative_placement
