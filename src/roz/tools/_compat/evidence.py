"""旧路径兼容，实际实现见 roz.functions.evidence.evidence。"""
import sys
from roz.functions.evidence import evidence

sys.modules[__name__] = evidence
