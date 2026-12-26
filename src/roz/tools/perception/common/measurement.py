"""把语义掩码与同一帧的光轴深度结合。几何缺失时仍保留二维候选。"""

import hashlib
import time
import uuid
from collections import OrderedDict


def visible_points(mask, depth, calibration, *, min_points=16, min_fraction=0.5):
    """以像素中心反投影到基座坐标系。返回质量说明和可用点云，绝不补全不可见表面。"""
    import numpy as np

    mask = np.asarray(mask)
    if mask.dtype != np.bool_ or mask.ndim != 2 or not mask.any():
        raise ValueError("需要非空的二维布尔掩码")
    total = int(mask.sum())
    quality = {
        "mask_pixels": total,
        "valid_points": 0,
        "valid_depth_fraction": 0.0,
        "usable_3d": False,
        "min_points": min_points,
        "min_fraction": min_fraction,
    }
    if depth is None:
        return {**quality, "reason": "当前帧没有获准使用的深度"}, None
    depth = np.asarray(depth, dtype=float)
    if depth.shape != mask.shape:
        return {**quality, "reason": "深度与掩码尺寸不一致"}, None
    valid = mask & np.isfinite(depth) & (depth > 0) & (depth < 10.0)
    count = int(valid.sum())
    quality.update(valid_points=count, valid_depth_fraction=count / total)
    if count < min_points or count / total < min_fraction:
        return {**quality, "reason": "有效深度点数或比例不足"}, None
    try:
        K = np.asarray(calibration["intrinsics"], dtype=float)
        transform = np.asarray(calibration["T_base_from_camera"], dtype=float)
        shape = (calibration["height"], calibration["width"])
    except (TypeError, KeyError, ValueError):
        return {**quality, "reason": "缺少相机到基座的有效标定"}, None
    if (
        shape != mask.shape
        or K.shape != (3, 3)
        or transform.shape != (4, 4)
        or not np.isfinite(K).all()
        or not np.isfinite(transform).all()
        or K[0, 0] <= 0
        or K[1, 1] <= 0
        or not np.allclose(K[2], [0, 0, 1])
        or not np.allclose(transform[3], [0, 0, 0, 1])
        or not np.allclose(transform[:3, :3].T @ transform[:3, :3], np.eye(3), atol=1e-7)
        or not np.isclose(np.linalg.det(transform[:3, :3]), 1.0, atol=1e-7)
        or not np.allclose([K[0, 1], K[1, 0]], [0, 0])
    ):
        return {**quality, "reason": "标定尺寸、内参或刚体变换无效"}, None
    y, x = np.nonzero(valid)
    z = depth[y, x]
    camera = np.column_stack(
        ((x + 0.5 - K[0, 2]) * z / K[0, 0], (y + 0.5 - K[1, 2]) * z / K[1, 1], z)
    )
    base = camera @ transform[:3, :3].T + transform[:3, 3]
    if not np.isfinite(base).all():
        return {**quality, "reason": "点云含无效坐标"}, None
    return {**quality, "usable_3d": True, "reason": "可见表面达到当前质量门槛"}, base


def read_points(session, item):
    """读取当前会话保存的点云，校验原始字节后才允许反序列化。"""
    import io

    import numpy as np

    data = (session.records.root / item["artifacts"]["points_base"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != item["sha256"]["points_base.npy"]:
        raise ValueError("点云摘要与拍摄记录不一致")
    return np.load(io.BytesIO(data), allow_pickle=False)


def read_mask(session, item):
    """读取已保存的候选掩码并核对摘要。"""
    import io

    import numpy as np
    from PIL import Image

    data = (session.records.root / item["artifacts"]["mask"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != item["sha256"]["mask.png"]:
        raise ValueError("掩码摘要与拍摄记录不一致")
    with Image.open(io.BytesIO(data)) as image:
        return np.array(image, dtype=bool)


class Measurements:
    """只接收当前会话保留的帧，分割服务不能访问场景或深度。"""

    def __init__(self, session, segmenter=None):
        self.session = session
        self.segmenter = segmenter
        self.candidates = {}
        # 只保留参与测量的帧元数据，原图可从有限缓存中淘汰。
        self.observations = {}
        self.outcomes = {}
        self.identities = {}
        self.appearances = {}
        self.supporting_views = {}
        self.verified_lifts = {}
        self.visual_probe_pairs = {}
        self.lift_static_reference = None
        self.segmentations = OrderedDict()
        self.frame_measurements = OrderedDict()
        self.prepared_grasp = None
        self.destination_regions = OrderedDict()
        self.released_openings = {}

    def current(self, obs_id):
        """分支或场景版本变化后，图像仍可回放，不能再用于规划。"""
        frame = self.session.sensing.captures.get(obs_id)
        if frame is None:
            return None
        meta = frame["metadata"]
        if (
            meta["branch"] != self.session.branch
            or meta["scene_revision"] != self.session.scene_revision
        ):
            return None
        return frame

    def for_planning(self, candidate_id):
        """只有仍在当前分支且几何可靠的候选才能交给抓取规划器。"""
        item = self.candidates.get(candidate_id)
        if not item or self.current(item["obs_id"]) is None or not item["quality"]["usable_3d"]:
            raise ValueError("候选已失效或缺少可靠三维数据，请重新观测")
        return item

    def measure(self, obs_id, target):
        """同一帧可查询不同目标。无匹配返回空列表，服务故障保留未知状态。"""
        return self.measure_with_prompt(obs_id, target, target)

    def measure_with_prompt(self, obs_id, target, prompt):
        """闭环可更换分割短语，候选仍使用原目标描述并单独记录推理输入。"""
        if (
            not isinstance(obs_id, str)
            or not isinstance(target, str)
            or not 1 <= len(target.strip()) <= 200
            or not isinstance(prompt, str)
            or not 1 <= len(prompt.strip()) <= 200
        ):
            raise ValueError("需要观测编号和 1 到 200 个字符的目标描述")
        frame = self.current(obs_id)
        measurement_key = (
            self.session.branch,
            self.session.scene_revision,
            obs_id,
            target.strip(),
            prompt.strip(),
        )
        if frame is not None and measurement_key in self.frame_measurements:
            self.frame_measurements.move_to_end(measurement_key)
            return {**self.frame_measurements[measurement_key], "reused_measurement": True}
        result = {"obs_id": obs_id, "target": target, "candidates": [], "status": "UNKNOWN"}
        if prompt != target:
            result["segmentation_prompt"] = prompt
        if frame is None:
            result["reason"] = "观测不存在、已过期或属于其他分支"
        elif self.segmenter is None:
            result["reason"] = "尚未配置分割服务"
        else:
            started = time.monotonic()
            # 语义模型只看 RGB 和短语。相同图像可以复用掩码，深度仍随本帧重算。
            rgb_digest = frame["metadata"].get("sha256", {}).get("rgb.png")
            key = (self.session.branch, rgb_digest, prompt.strip())
            cached = self.segmentations.get(key) if rgb_digest else None
            try:
                masks, source = (
                    self.segmenter.segment(frame["rgb"].copy(), prompt.strip())
                    if cached is None
                    else cached
                )
            except (OSError, ValueError, RuntimeError, TimeoutError) as error:
                result["reason"] = "分割调用失败，未确认目标是否存在"
                result["error"] = type(error).__name__
            else:
                result.update(
                    source=source,
                    status="PASS",
                    duration_s=time.monotonic() - started,
                    reused_segmentation=cached is not None,
                )
                group = uuid.uuid4().hex
                for mask, score in masks:
                    item = self.save(frame, mask, score, source, target.strip(), len(masks))
                    item["measurement_group"] = group
                    result["candidates"].append(item)
                if not masks:
                    result["reason"] = "没有匹配候选"
                if rgb_digest:
                    self.segmentations[key] = masks, source
                    self.segmentations.move_to_end(key)
                    if len(self.segmentations) > 16:
                        self.segmentations.popitem(last=False)
        event = self.session.event("semantic_measurement", obs_id=obs_id, measurement=result)
        receipt = {**result, "evidence_event": event["id"]}
        if receipt["status"] == "PASS":
            self.frame_measurements[measurement_key] = receipt
            if len(self.frame_measurements) > 64:
                self.frame_measurements.popitem(last=False)
        return receipt

    def save(self, frame, mask, score, source, target, matches):
        """保存单个候选的真实掩码和点云，响应只返回相对路径和几何摘要。"""
        import numpy as np
        from PIL import Image

        if mask.shape != frame["rgb"].shape[:2] or not np.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("分割服务返回的尺寸或分数无效")
        from roz.tools.perception.common.target_identity import appearance

        meta = frame["metadata"]
        quality, points = visible_points(mask, frame["depth"], meta["calibration"])
        y, x = np.nonzero(mask)
        cid = uuid.uuid4().hex[:16]
        directory = f"artifacts/sensing/{meta['obs_id']}/{cid}"
        folder = self.session.records.root / directory
        folder.mkdir()
        Image.fromarray(mask).save(folder / "mask.png")
        paths = {"mask": directory + "/mask.png"}
        reference = None
        if points is not None:
            np.save(folder / "points_base.npy", points, allow_pickle=False)
            paths["points_base"] = directory + "/points_base.npy"
            reference = np.median(points, axis=0).tolist()
        item = {
            "candidate_id": cid,
            "target": target,
            "matches": matches,
            "obs_id": meta["obs_id"],
            "source": source,
            "score": float(score),
            "bbox_xyxy": [int(x.min()), int(y.min()), int(x.max() + 1), int(y.max() + 1)],
            "frame": "base",
            "units": "m",
            "visible_reference": reference,
            "quality": quality,
            "capture_evidence_event": frame["event"],
            "artifacts": paths,
            "sha256": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()
            },
        }
        self.observations[meta["obs_id"]] = meta
        self.candidates[cid] = item
        self.appearances[cid] = appearance(frame["rgb"][mask])
        return item
