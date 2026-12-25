"""旧路径兼容，实际实现见 roz.functions.geometry.destination_reprojection。"""
import sys
from roz.functions.geometry import destination_reprojection

sys.modules[__name__] = destination_reprojection
