"""旧路径兼容，实际实现见 roz.tools.perception.common.candidate_image。"""
import sys
from roz.tools.perception.common import candidate_image

sys.modules[__name__] = candidate_image
