"""旧路径兼容，实际实现见 roz.tools.action.single.learned。"""
import sys
from roz.tools.action.single import learned

sys.modules[__name__] = learned
