"""旧路径兼容，实际实现见 roz.tools.planning.single.carry_route。"""
import sys
from roz.tools.planning.single import carry_route

sys.modules[__name__] = carry_route
