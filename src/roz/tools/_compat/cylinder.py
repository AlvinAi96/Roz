"""旧路径兼容，实际实现见 roz.tools.planning.single.cylinder。"""
import sys
from roz.tools.planning.single import cylinder

sys.modules[__name__] = cylinder
