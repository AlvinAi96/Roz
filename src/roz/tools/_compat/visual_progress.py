"""旧路径兼容，实际实现见 roz.tools.verification.common.visual_progress。"""
import sys
from roz.tools.verification.common import visual_progress

sys.modules[__name__] = visual_progress
