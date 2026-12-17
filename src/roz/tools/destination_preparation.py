"""在检查与抓取期间准备目的地几何，放置前按新帧复核。"""

import hashlib
import io
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor

from roz.tools.destination_identity import saved_depth
from roz.tools.measurement import read_mask, read_points
from roz.tools.placement_geometry import placement_region


def prepare_region(points, relation):
    """工作线程只接收调用者复制的点云和放置关系。"""
    started = time.monotonic()
    try:
        region = placement_region(points, relation)
    except ValueError:
        region = None
    return region, started, time.monotonic()


def reference_frame(runtime, obs_id):
    """加载本分支的目的地参考帧，归档从摘要复核后才能使用。"""
    import numpy as np
    from PIL import Image

    metadata = runtime.measurements.observations.get(obs_id)
    if (metadata is None or metadata["branch"] != runtime.branch
            or metadata["scene_revision"] > runtime.scene_revision):
        raise ValueError("缺少本分支的目的地参考帧")
    frame = runtime.sensing.captures.get(obs_id)
    if frame is not None:
        return frame
    data = (runtime.records.root / metadata["artifacts"]["rgb"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != metadata["sha256"]["rgb.png"]:
        raise ValueError("目的地图像归档摘要发生变化")
    with Image.open(io.BytesIO(data)) as image:
        rgb = np.array(image.convert("RGB"))
    return {"metadata": metadata, "rgb": rgb, "depth": saved_depth(runtime, metadata)}


class DestinationPreparation:
    def __init__(self, runtime, destination_id, relation):
        self.runtime = runtime
        self.relation = relation
        self.item = runtime.measurements.candidates.get(destination_id)
        if self.item is None or not self.item["quality"]["usable_3d"]:
            raise ValueError("目的地缺少可靠三维观测")
        self.frame = reference_frame(runtime, self.item["obs_id"])
        self.mask = read_mask(runtime, self.item)
        self.region_key = destination_id, relation
        self.started = time.monotonic()
        cached = runtime.measurements.destination_regions.get(self.region_key)
        event = runtime.event(
            "destination_preparation_started",
            reference_id=destination_id,
            capture_id=self.item["obs_id"],
            relation=relation,
            reused_region=cached is not None,
        )
        self.start_event = event["id"]
        self.executor = None
        if cached is not None:
            self.future = Future()
            self.future.set_result((cached, self.started, self.started))
        else:
            points = read_points(runtime, self.item)
            self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="roz-destination")
            try:
                self.future = self.executor.submit(prepare_region, points, relation)
            except BaseException:
                self.executor.shutdown(wait=False, cancel_futures=True)
                raise
        self.checks = 0

    def foreground_finished(self, begin):
        end = time.monotonic()
        if self.future.done():
            _, start, stop = self.future.result()
            self.runtime.event(
                "destination_preparation_overlap",
                preparation_event=self.start_event,
                overlap_s=max(0.0, min(end, stop) - max(begin, start)),
                compute_s=stop - start,
            )

    def close(self):
        if self.executor is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)
        if not self.checks:
            self.runtime.event("destination_preparation_unused", preparation_event=self.start_event)

    def confirm(self, capture_id):
        """复核原掩码覆盖范围。变化或不可见时交给正常分割。"""
        self.checks += 1
        reason = "后台几何尚未就绪"
        compute_s = None
        if self.future.done():
            prepared, start, stop = self.future.result()
            if prepared is not None:
                cached = self.runtime.measurements.destination_regions
                cached[self.region_key] = prepared
                cached.move_to_end(self.region_key)
                if len(cached) > 16:
                    cached.popitem(last=False)
            compute_s = stop - start
            reason = "新图未确认原目的地表面"
            new = self.matching_frame(capture_id)
            if prepared is not None and new is not None and self.compatible(new):
                # 使用新帧保存候选，准备产物只用于已核对的静止目的地。
                fresh = self.runtime.measurements.save(
                    new,
                    self.mask,
                    self.item["score"],
                    "静止表面 RGB-D 复核",
                    self.item["target"],
                    1,
                )
                if fresh["quality"]["usable_3d"]:
                    fresh["measurement_group"] = uuid.uuid4().hex
                    event = self.runtime.event(
                        "destination_preparation_used",
                        preparation_event=self.start_event,
                        capture_id=new["metadata"]["capture_id"],
                        candidate_id=fresh["candidate_id"],
                        compute_s=compute_s,
                        elapsed_s=time.monotonic() - self.started,
                    )
                    return dict(
                        status="PASS",
                        candidate_id=fresh["candidate_id"],
                        evidence_event=event["id"],
                        prepared_region=prepared,
                    )
        event = self.runtime.event(
            "destination_preparation_fallback",
            preparation_event=self.start_event,
            capture_id=capture_id,
            reason=reason,
            compute_s=compute_s,
        )
        return dict(status="UNKNOWN", reason=reason, evidence_event=event["id"])

    def matching_frame(self, capture_id):
        """补拍高分图时，查找同版次下已有的原标定帧。"""
        new = self.runtime.measurements.current(capture_id)
        calibration = self.frame["metadata"]["calibration_sha256"]
        if new is None or new["metadata"]["calibration_sha256"] == calibration:
            return new
        reference = new["metadata"]
        for frame in reversed(self.runtime.sensing.captures.values()):
            meta = frame["metadata"]
            if meta["calibration_sha256"] == calibration and all(
                meta[field] == reference[field] for field in ("branch", "scene_revision", "camera")
            ):
                return frame
        return new

    def compatible(self, new):
        """固定标定下比较全掩码深度和颜色，遮挡时回退。"""
        import numpy as np

        old, mask = self.frame, self.mask
        om, nm = old["metadata"], new["metadata"]
        if (
            om["branch"] != nm["branch"]
            or om["camera"] != nm["camera"]
            or om["calibration_sha256"] != nm["calibration_sha256"]
            or old["depth"] is None
            or new["depth"] is None
            or mask.sum() < 64
            or nm["scene_revision"] < om["scene_revision"]
        ):
            return False
        retained = np.isfinite(old["depth"][mask]) & (old["depth"][mask] > 0)
        if retained.mean() < 0.97:
            return False
        same_depth = np.abs(new["depth"][mask][retained] - old["depth"][mask][retained]) <= 0.001
        color_delta = np.abs(new["rgb"][mask].astype(np.int16) - old["rgb"][mask])
        return bool(same_depth.mean() >= 0.995 and (color_delta.max(axis=1) <= 6).mean() >= 0.995)
