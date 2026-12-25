"""旧路径兼容，实际实现见 roz.tools.verification.common.grasp_check。"""
import sys
from roz.tools.verification.common import grasp_check

sys.modules[__name__] = grasp_check
