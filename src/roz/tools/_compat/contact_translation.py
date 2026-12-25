"""旧路径兼容，实际实现见 roz.tools.action.single.contact_translation。"""
import sys
from roz.tools.action.single import contact_translation

sys.modules[__name__] = contact_translation
