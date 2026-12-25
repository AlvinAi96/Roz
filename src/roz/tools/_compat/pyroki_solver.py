"""旧路径兼容，实际实现见 roz.tools.planning.single.pyroki_solver。"""
import sys
from roz.tools.planning.single import pyroki_solver

sys.modules[__name__] = pyroki_solver
