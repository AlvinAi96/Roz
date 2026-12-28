"""在重跑时找回动作前可见的 RGB-D 证据。只读取原分支已记录的传感器文件。"""

from copy import deepcopy
import io
from pathlib import Path

from roz.runtime.checkpoint.archive import Archive, checked, write

# 不保存仿真对象、判分、规划器或已生成的动作。保留当前目标在不同视角中的观测编号。
_FIELDS = (
    "observations",
    "candidates",
    "identities",
    "appearances",
    "supporting_views",
    "verified_lifts",
    "released_openings",
    "visual_probe_pairs",
)


def references(runtime):
    return deepcopy({k: getattr(runtime.measurements, k) for k in _FIELDS})


def _copy(source, output, record, keys):
    result = {}
    for key in keys:
        if key not in record.get("artifacts", {}):
            continue
        relative = Path(record["artifacts"][key])
        original = source / relative
        if (
            relative.parts[:2] != ("artifacts", "sensing")
            or ".." in relative.parts
            or not original.resolve().is_relative_to(source / "artifacts/sensing")
        ):
            raise ValueError("观测文件不在原传感器目录内")
        data = checked(original, record["sha256"][relative.name])
        write(output / relative, data)
        result[key] = data
    return result


def restore_evidence(runtime, source, events, start, saved):
    """保留程序中引用的原编号。旧帧可作历史参照，只有本步观测可用于新动作。"""
    step, branch = start["env_step"], start["branch"]
    output = runtime.records.root
    visual = runtime.measurements
    if saved is not None:
        fields = saved if isinstance(saved, dict) else Archive(source).unpack(saved)
        for key in _FIELDS:
            setattr(visual, key, fields[key])
        for item in visual.candidates.values():
            _copy(source, output, item, ("mask", "points_base"))

    frames = {}
    for e in events:
        if e["id"] >= start["id"]:
            break
        if e["kind"] not in ("rgbd_capture", "rgbd_measurement"):
            continue
        if e["branch"] != branch or e["env_step"] > step:
            continue
        if e["kind"] == "rgbd_capture":
            meta = e["capture"]
            frames[meta["capture_id"]] = (meta, e["id"])
        if e["kind"] == "rgbd_measurement" and e["env_step"] == step:
            m = e["measurement"]
            if m["status"] != "PASS" or m.get("scene_revision") != runtime.scene_revision:
                continue
            _copy(source, output, m, ("mask", "points_world"))
            runtime.sensing.measurements[e["id"]] = {
                **m,
                "branch": runtime.branch,
                "evidence_event": e["id"],
            }

    recent = set(list(frames)[-32:])
    for name, (meta, event) in frames.items():
        current = name in recent and meta["scene_revision"] == runtime.scene_revision
        if not current and name not in visual.observations:
            continue
        if meta["sensor_profile"] != runtime.access.sensors:
            raise ValueError("观测权限与原快照不一致")
        if ("depth" in meta["artifacts"]) != (runtime.access.sensors == "rgbd"):
            raise ValueError("深度图与本轮传感器权限不符")
        files = _copy(source, output, meta, ("rgb", "depth"))
        if current:
            import numpy as np
            from PIL import Image

            with Image.open(io.BytesIO(files["rgb"])) as image:
                rgb = np.array(image)
            depth = (
                np.load(io.BytesIO(files["depth"]), allow_pickle=False)
                if "depth" in files
                else None
            )
            runtime.sensing.captures[name] = dict(
                metadata={**meta, "branch": runtime.branch}, event=event, rgb=rgb, depth=depth
            )
    runtime.event(
        "replay_evidence",
        source_event=start["id"],
        captures=list(runtime.sensing.captures),
        measurements=list(runtime.sensing.measurements),
        candidates=len(visual.candidates),
    )
