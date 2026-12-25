"""旧路径兼容，实际实现见 roz.tools.perception.common.contact_alignment。"""
import sys
from roz.tools.perception.common import contact_alignment

sys.modules[__name__] = contact_alignment
