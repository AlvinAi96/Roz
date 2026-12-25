"""旧路径兼容，实际实现见 roz.functions.kinematics.pose_ik。"""
import sys
from roz.functions.kinematics import pose_ik

sys.modules[__name__] = pose_ik
