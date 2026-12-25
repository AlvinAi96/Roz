"""旧路径兼容，实际实现见 roz.tools.verification.common.destination_identity。"""
import sys
from roz.tools.verification.common import destination_identity

sys.modules[__name__] = destination_identity
