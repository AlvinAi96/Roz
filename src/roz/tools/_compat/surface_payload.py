"""旧路径兼容，实际实现见 roz.functions.geometry.surface_payload。"""
import sys
from roz.functions.geometry import surface_payload

sys.modules[__name__] = surface_payload
