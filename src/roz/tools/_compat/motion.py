"""旧路径兼容，实际实现见 roz.tools.planning.single.motion。"""
import sys
from roz.tools.planning.single import motion

sys.modules[__name__] = motion
