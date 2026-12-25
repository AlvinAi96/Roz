"""旧路径兼容，实际实现见 roz.tools.verification.common.checks。"""
import sys
from roz.tools.verification.common import checks

sys.modules[__name__] = checks
