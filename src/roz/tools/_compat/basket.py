"""旧路径兼容，实际实现见 roz.tools.perception.common.basket。"""
import sys
from roz.tools.perception.common import basket

sys.modules[__name__] = basket
