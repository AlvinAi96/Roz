"""旧路径兼容，实际实现见 roz.tools.perception.common.sensing。"""
import sys
from roz.tools.perception.common import sensing

sys.modules[__name__] = sensing
