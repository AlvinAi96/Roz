"""旧路径兼容，实际实现见 roz.tools.perception.common.target_identity。"""
import sys
from roz.tools.perception.common import target_identity

sys.modules[__name__] = target_identity
