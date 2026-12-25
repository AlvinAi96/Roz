"""旧路径兼容，实际实现见 roz.tools.verification.common.place_check。"""
import sys
from roz.tools.verification.common import place_check

sys.modules[__name__] = place_check
