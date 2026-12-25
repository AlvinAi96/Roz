"""旧路径兼容，实际实现见 roz.tools.action.single.trial_lift。"""
import sys
from roz.tools.action.single import trial_lift

sys.modules[__name__] = trial_lift
