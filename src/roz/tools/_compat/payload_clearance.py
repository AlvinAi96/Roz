"""旧路径兼容，实际实现见 roz.tools.planning.single.payload_clearance。"""
import sys
from roz.tools.planning.single import payload_clearance

sys.modules[__name__] = payload_clearance
