"""旧路径兼容，实际实现见 roz.tools.planning.single.lift_preview。"""
import sys
from roz.tools.planning.single import lift_preview

sys.modules[__name__] = lift_preview
