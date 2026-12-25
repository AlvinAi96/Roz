"""旧路径兼容，实际实现见 roz.functions.geometry.stereo。"""
import sys
from roz.functions.geometry import stereo

sys.modules[__name__] = stereo
