"""旧路径兼容，实际实现见 roz.functions.geometry.destination_preparation。"""
import sys
from roz.functions.geometry import destination_preparation

sys.modules[__name__] = destination_preparation
