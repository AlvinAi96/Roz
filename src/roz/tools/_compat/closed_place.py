"""旧路径兼容，实际实现见 roz.tools.action.single.closed_place。"""
import sys
from roz.tools.action.single import closed_place

sys.modules[__name__] = closed_place
