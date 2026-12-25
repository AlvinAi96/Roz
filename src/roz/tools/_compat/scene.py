"""旧路径兼容，实际实现见 roz.tools.planning.common.scene。"""
import sys
from roz.tools.planning.common import scene

sys.modules[__name__] = scene
