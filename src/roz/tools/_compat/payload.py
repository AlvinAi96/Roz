"""旧路径兼容，实际实现见 roz.functions.geometry.payload。"""
import sys
from roz.functions.geometry import payload

sys.modules[__name__] = payload
