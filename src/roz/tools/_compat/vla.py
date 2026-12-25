"""旧路径兼容，实际实现见 roz.tools.action.single.vla。"""
import sys
from roz.tools.action.single import vla

sys.modules[__name__] = vla
