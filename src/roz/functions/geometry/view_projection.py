"""从相机标定估计目标在图中的位置和视野边界。"""


def view_margin(camera, point):
    """三维点到最近画面边界平面的有符号距离，单位米。正值在视野内，不保证无遮挡。"""
    import numpy as np

    height, width = camera["rgb"].shape[:2]
    x, y, z = camera["intrinsic_cv"] @ camera["extrinsic_cv"][:3]
    # 针孔投影的四个不等式。把平面法向量归一化后，距离可与夹爪尺寸比较。
    planes = np.array([x, y, (width - 1) * z - x, (height - 1) * z - y])
    norms = np.linalg.norm(planes[:, :3], axis=1)
    if not np.isfinite(planes).all() or np.any(norms == 0):
        raise ValueError("相机标定无效")
    return float(np.min((planes @ np.r_[point, 1]) / norms))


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
