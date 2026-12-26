#!/usr/bin/env python3
"""Encode sealed main-camera observations; this is not a real-time recording.

Operator-only export. Never feeds evaluator results back to a live policy.
Requires OpenCV in the independent simulation environment.
"""

import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(case, output, fps):
    import cv2

    case = case.resolve()
    output = output.resolve()
    if output == case or case in output.parents:
        raise ValueError("output must be outside the canonical case")
    seal = json.loads((case / "seal.json").read_text())
    result = json.loads((case / "result.json").read_text())
    digest = hashlib.sha256(
        json.dumps(result, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    if digest != seal["result_hash"]:
        raise ValueError("result seal mismatch")
    events = case / "run/events.jsonl"
    if sha(events) != seal["artifacts"]["run/events.jsonl"]:
        raise ValueError("event seal mismatch")
    frames = []
    for line in events.read_text().splitlines():
        event = json.loads(line)
        if event.get("kind") != "observation" or not event.get("frame"):
            continue
        path = (case / "run" / event["frame"]).resolve()
        if case not in path.parents or path.is_symlink():
            raise ValueError("invalid observation path")
        relative = path.relative_to(case).as_posix()
        expected = seal["artifacts"][relative]
        if sha(path) != expected:
            raise ValueError("observation seal mismatch")
        frames.append(
            {"event": event["id"], "time": event["time"], "path": relative, "sha256": expected}
        )
    if not frames:
        raise ValueError("no recorded observation frames")
    output.mkdir(parents=True, exist_ok=True)
    video = output / (case.name + ".webm")
    sidecar = output / (case.name + "-replay.json")
    if video.exists() or sidecar.exists():
        raise ValueError("refusing to replace an existing replay")
    first = cv2.imread(str(case / frames[0]["path"]))
    if first is None:
        raise ValueError("cannot decode source PNG")
    height, width = first.shape[:2]
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"VP80"), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError("VP8 encoder unavailable")
    try:
        for frame in frames:
            pixels = cv2.imread(str(case / frame["path"]))
            if pixels is None or pixels.shape != first.shape:
                raise ValueError("source PNG resolution changed")
            writer.write(pixels)
    finally:
        writer.release()
    reader = cv2.VideoCapture(str(video))
    decoded = 0
    try:
        while True:
            ok, pixels = reader.read()
            if not ok:
                break
            if pixels.shape != first.shape:
                raise ValueError("decoded video resolution changed")
            decoded += 1
    finally:
        reader.release()
    if decoded != len(frames):
        raise ValueError("decoded frame count mismatch")
    record = {
        "schema": 1,
        "case": result["case"],
        "task_status": result["task_status"],
        "execution_status": result["execution_status"],
        "eligible": result["eligible"],
        "plan_id": result["plan_id"],
        "canonical_seal_sha256": sha(case / "seal.json"),
        "verified_scope": "sealed result, complete observation events file and every exported source PNG",
        "source_frames": frames,
        "fps": fps,
        "frame_count": len(frames),
        "decoded_frame_count": decoded,
        "width": width,
        "height": height,
        "duration_s": len(frames) / fps,
        "scope": "all recorded main-camera observation PNGs in event order; reasoning and waits omitted; not continuous real-time video; no generated/interpolated frames",
        "video": video.name,
        "video_sha256": sha(video),
        "export_script_sha256": sha(Path(__file__)),
    }
    sidecar.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return {
        key: record[key]
        for key in (
            "case",
            "task_status",
            "frame_count",
            "decoded_frame_count",
            "fps",
            "duration_s",
            "video",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fps", type=float, required=True)
    args = parser.parse_args()
    if not 0 < args.fps <= 60:
        parser.error("fps must be positive and at most 60")
    print(json.dumps(export(args.case, args.output, args.fps)))
