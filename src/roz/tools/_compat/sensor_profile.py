"""旧路径兼容，实际实现见 roz.tools.perception.common.sensor_profile。"""
import sys
from roz.tools.perception.common import sensor_profile

sys.modules[__name__] = sensor_profile
