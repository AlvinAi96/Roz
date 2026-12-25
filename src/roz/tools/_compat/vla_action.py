"""旧路径兼容，实际实现见 roz.tools.action.single.vla_action。"""
import sys
from roz.tools.action.single import vla_action

sys.modules[__name__] = vla_action
