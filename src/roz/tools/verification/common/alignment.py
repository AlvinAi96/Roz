"""使用标定深度检查工具作用方向。"""

import numpy as np
from roz.tools.perception.common.depth import measure


def alignment(camera, pixels):
    """从当前深度反投影工具后部、作用端和目标，计算投影距离和横向误差。"""

    if camera is None or len(pixels) != 3:
        raise ValueError("请在当前画面选择工具后部、作用端、目标三个像素")
    points = measure(camera, pixels)
    if any(p is None for p in points):
        raise ValueError("存在无效深度，请换可见点")
    back, tip, target = np.asarray(points)
    axis = tip - back
    size = np.linalg.norm(axis)
    if size < 0.015:
        raise ValueError("工具选点过近，方向不可靠")
    axis /= size
    gap = float((target - tip) @ axis)
    lateral = target - tip - gap * axis
    return dict(
        axis=axis.round(4).tolist(),
        gap=round(gap, 4),
        tip_correction=lateral.round(4).tolist(),
        lateral_mm=round(float(np.linalg.norm(lateral) * 1000), 1),
    )
