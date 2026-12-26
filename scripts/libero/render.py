"""从封存的动作序列离线渲染双相机 MP4，同时复核动作和原生终局。"""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from roz.envs import create_backend
from roz.eval.evidence import verify_results
from roz.memory.library import file_hash
from roz.records.store import atomic_json, digest, read_events

FPS = 20


def render_case(plan_path, plan, row, output, ffmpeg):
    """输出初始帧和每个已确认动作后的双视角帧，画面省去模型等待。"""
    import numpy as np

    case = row["case"]
    run = plan_path.parent / "cases" / case["id"] / "run"
    events, torn = read_events(run / "events.jsonl")
    if torn or any(
        event["kind"] in ("restored", "action_error") or event["branch"] != "main"
        for event in events
    ):
        raise ValueError(f"{case['id']} 的记录不能逐动作重放")
    actions = [event for event in events if event["kind"] == "action"]
    total = row["report"]["actions_confirmed"]
    if not actions or sum(event["actual_steps"] for event in actions) != total:
        raise ValueError(f"{case['id']} 的动作对账失败")
    backend = create_backend(case["backend"], case["seed"], plan["limits"]["actions"])
    try:
        with subprocess.Popen(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "rawvideo",
                "-pixel_format",
                "rgb24",
                "-video_size",
                "1024x512",
                "-framerate",
                str(FPS),
                "-i",
                "pipe:0",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output),
            ],
            stdin=subprocess.PIPE,
        ) as encoder:

            def frame():
                images = [
                    backend.capture_rgbd(camera, resolution=512)[0]
                    for camera in ("agentview", "robot0_eye_in_hand")
                ]
                encoder.stdin.write(np.concatenate(images, axis=1).tobytes())

            try:
                frame()
                steps = 0
                max_error = 0.0
                for event in actions:
                    for _ in range(event["actual_steps"]):
                        observation = backend.step(event["action"])
                        steps += 1
                        frame()
                    for key in ("joints", "eef", "gripper_qpos"):
                        delta = np.abs(np.subtract(observation[key], event["observation"][key]))
                        max_error = max(max_error, float(delta.max()))
                        if not np.isfinite(delta).all() or delta.max() > 1e-5:
                            raise ValueError(f"{case['id']} 第 {steps} 步的 {key} 与封存不符")
                    if steps != event["env_step"] or observation["steps"] != steps:
                        raise ValueError(f"{case['id']} 的场景步数与封存不符")
            finally:
                encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("FFmpeg 编码失败")
        native = backend.check({"kind": "task_success"}).status
        if native != row["task_status"]:
            raise ValueError(f"{case['id']} 的重放终局与封存不符")
        return {
            "schema": 1,
            "case": case["id"],
            "plan_id": plan["plan_id"],
            "result_hash": digest(row),
            "sha256": file_hash(output),
            "fps": FPS,
            "steps": steps,
            "native": native,
            "max_state_error": max_error,
        }
    finally:
        backend.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    plan, rows = verify_results(args.plan)
    access = plan["information_access"]
    if any(access[key] for key in ("privileged", "task_prior", "trusted_code")):
        raise SystemExit("仅支持默认权限的封存评测")
    args.out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out) as temp:
        for row in rows:
            if not row.get("report") or row["task_status"] not in ("PASS", "FAIL"):
                raise ValueError(f"{row['case']['id']} 缺少可核对的完整结果")
            video = Path(temp) / (row["case"]["id"] + ".mp4")
            result = render_case(args.plan.resolve(), plan, row, video, args.ffmpeg)
            video.replace(args.out / video.name)
            atomic_json(args.out / video.with_suffix(".json").name, result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
