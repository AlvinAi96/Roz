"""旧路径兼容，实际实现见 roz.tools.planning.single.prepare。"""
import sys
from roz.tools.planning.single import prepare

sys.modules[__name__] = prepare
