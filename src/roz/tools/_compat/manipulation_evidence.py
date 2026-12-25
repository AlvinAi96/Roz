"""旧路径兼容，实际实现见 roz.functions.evidence.manipulation_evidence。"""
import sys
from roz.functions.evidence import manipulation_evidence

sys.modules[__name__] = manipulation_evidence
