"""在当前相机帧上选择实例，深度单位为毫米。"""

import numpy as np
from scipy import ndimage


def patch(rgb, pixel):
    """从用户点选的局部颜色求连通区域，拒绝明显的背景。"""
    u, v = pixel
    h, w = rgb.shape[:2]
    if not (0 <= u < w and 0 <= v < h):
        raise ValueError("像素超出画面")
    delta = np.linalg.norm(rgb.astype(float) - rgb[v, u], axis=-1)
    labels, _ = ndimage.label(delta < 64)
    mask = labels == labels[v, u]
    if mask.sum() < 20 or mask.mean() > 0.35:
        raise ValueError("连通区域不可靠，换一个内部点")
    return mask


def cloud(camera, mask, *, erode=True):
    """剔除无效深度，反投影到机器人世界系。"""
    v, u = np.nonzero(ndimage.binary_erosion(mask) if erode and mask.sum() > 180 else mask)
    depth = camera["depth"].squeeze()[v, u].astype(float) / 1000
    good = np.isfinite(depth) & (depth > 0)
    if good.sum() < 12:
        raise ValueError("可见深度不足")
    rays = np.linalg.solve(camera["intrinsic_cv"], np.stack((u, v, np.ones_like(u)))[:, good])
    ext = camera["extrinsic_cv"]
    points = (ext[:3, :3].T @ (rays * depth[good] - ext[:3, 3:4])).T
    if not np.isfinite(points).all():
        raise ValueError("相机标定无效")
    return points


def describe(camera, mask):
    """主轴只表示可见轮廓，不推断物体正反面。"""
    xyz = cloud(camera, mask)
    z0, z1 = np.percentile(xyz[:, 2], [3, 97])
    xy = xyz[:, :2]
    _, axes = np.linalg.eigh(np.cov(xy.T))
    axes = axes[:, ::-1]
    lo, hi = np.percentile(xy @ axes, [2, 98], axis=0)
    center = axes @ ((lo + hi) / 2)
    width, length = hi - lo
    yaw = float(np.degrees(np.arctan2(*axes[::-1, 0])) % 180)
    v, u = np.nonzero(mask)
    return dict(
        center=np.r_[center, (z0 + z1) / 2].round(4).tolist(),
        span=np.r_[hi - lo, z1 - z0].round(4).tolist(),
        axis=round(yaw, 1) if width > 1.2 * length else None,
        box=[int(u.min()), int(v.min()), int(u.max()), int(v.max())],
        clipped=bool(
            u.min() == 0
            or v.min() == 0
            or u.max() == mask.shape[1] - 1
            or v.max() == mask.shape[0] - 1
        ),
    )


def instances(camera, segmenter, label, pixel=None, *, opening=None):
    """优先使用点选匹配的实例，文本未命中时允许退到局部表面。"""
    rgb = camera["rgb"]
    if pixel is not None:
        if len(pixel) != 2 or not (0 <= pixel[0] < rgb.shape[1] and 0 <= pixel[1] < rgb.shape[0]):
            raise ValueError("像素超出画面")
    masks = []
    if segmenter and label:
        masks, _ = segmenter.segment(rgb, label)
    result = []
    for mask, score in sorted(masks, key=lambda x: -x[1]):
        if pixel is not None and not mask[pixel[1], pixel[0]]:
            continue
        try:
            result.append(dict(describe(camera, mask), source="sam3", score=round(score, 3)))
        except ValueError:
            continue
        if opening:
            from .contact import sections, rim_bounds

            result[-1]["sections"] = sections(cloud(camera, mask), result[-1]["axis"], opening)
            rim = rim_bounds(camera, mask, result[-1])
            if rim is not None:
                result[-1]["rim"] = rim
        if len(result) >= (1 if pixel is not None else 3):
            break
    if not result and pixel is not None:
        result.append(dict(describe(camera, patch(rgb, pixel)), source="patch"))
    return result


def color_candidates(camera, label):
    """用公开颜色词寻找显著同色区域。颜色不足以证明物体身份。"""
    import re
    from PIL import ImageColor

    rgb = camera["rgb"]
    for token in re.findall("[a-z]+", label.lower()):
        if token not in ImageColor.colormap:
            continue
        base = np.asarray(ImageColor.getrgb(token), float)
        if np.ptp(base) < 50:
            continue
        base -= base.mean()
        values = rgb.astype(float)
        residual = values - values.mean(axis=-1, keepdims=True)
        strength = np.linalg.norm(residual, axis=-1)
        similarity = residual @ (base / np.linalg.norm(base)) / np.maximum(strength, 1)
        labels, _ = ndimage.label((strength > 45) & (similarity > 0.94))
        counts = np.bincount(labels.ravel())
        items = []
        for i in np.argsort(counts[1:])[::-1][:3] + 1:
            if not 75 <= counts[i] <= labels.size * 0.25:
                continue
            try:
                item = describe(camera, labels == i)
            except ValueError:
                continue
            items.append(dict(item, source="color_only", color=token))
        return items
    return []
