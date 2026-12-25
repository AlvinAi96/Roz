"""旧路径兼容，实际实现见 roz.tools.action.single.view_adjustment。"""
import sys
from roz.tools.action.single import view_adjustment

sys.modules[__name__] = view_adjustment
