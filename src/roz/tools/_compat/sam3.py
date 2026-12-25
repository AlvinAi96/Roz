"""旧路径兼容，实际实现见 roz.tools.perception.common.sam3。"""
import sys
from roz.tools.perception.common import sam3

sys.modules[__name__] = sam3
