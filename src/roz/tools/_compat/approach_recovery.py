"""旧路径兼容，实际实现见 roz.tools.planning.single.approach_recovery。"""
import sys
from roz.tools.planning.single import approach_recovery

sys.modules[__name__] = approach_recovery
