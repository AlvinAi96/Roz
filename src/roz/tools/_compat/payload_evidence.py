"""旧路径兼容，实际实现见 roz.tools.verification.single.payload_evidence。"""
import sys
from roz.tools.verification.single import payload_evidence

sys.modules[__name__] = payload_evidence
