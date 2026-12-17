"""由同一目标的当前三维表面为辅助相机提供分割提示。"""


def project_target_box(points, calibration):
    """从真实测量投影目标角范围，框外及遮挡处仍没有物体证据。"""
    import numpy as np

    transform = np.asarray(calibration["T_base_from_camera"])
    intrinsics = np.asarray(calibration["intrinsics"])
    optical = (points - transform[:3, 3]) @ transform[:3, :3]
    positive = optical[optical[:, 2] > 0] @ intrinsics.T
    if len(positive) < 64:
        return None
    pixels = positive[:, :2] / positive[:, 2, None]
    left, right = np.quantile(pixels, [0.02, 0.98], axis=0)
    padding = (right - left) * 0.12
    size = np.array([calibration["width"], calibration["height"]])
    lower = np.clip(left - padding, 0, size)
    upper = np.clip(right + padding, 0, size)
    extent = upper - lower
    if min(extent) < 16:
        return None
    center = (lower + upper) / 2 / size
    # 补偿浮点等式在图像边缘造成的次像素舍入，所截区域不会扩大。
    width = np.minimum(extent / size, 2 * np.minimum(center, 1 - center))
    return np.r_[center, width].tolist()
