"""旧路径兼容，实际实现见 roz.tools.planning.single.control。"""
import sys
from roz.tools.planning.single import control

sys.modules[__name__] = control
