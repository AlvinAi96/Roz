"""旧路径兼容，实际实现见 roz.tools.action.single.tracking。"""
import sys
from roz.tools.action.single import tracking

sys.modules[__name__] = tracking
