"""旧路径兼容，实际实现见 roz.tools.action.single.visual_descent。"""
import sys
from roz.tools.action.single import visual_descent

sys.modules[__name__] = visual_descent
