"""旧路径兼容，实际实现见 roz.tools.perception.common.measurement。"""
import sys
from roz.tools.perception.common import measurement

sys.modules[__name__] = measurement
