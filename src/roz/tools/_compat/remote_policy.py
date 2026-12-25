"""旧路径兼容，实际实现见 roz.tools.action.single.remote_policy。"""
import sys
from roz.tools.action.single import remote_policy

sys.modules[__name__] = remote_policy
