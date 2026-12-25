"""旧路径兼容，实际实现见 roz.tools.planning.single.approach。"""
import sys
from roz.tools.planning.single import approach

sys.modules[__name__] = approach
