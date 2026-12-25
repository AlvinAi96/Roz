"""旧路径兼容，实际实现见 roz.tools.action.single.vla_protocol。"""
import sys
from roz.tools.action.single import vla_protocol

sys.modules[__name__] = vla_protocol
