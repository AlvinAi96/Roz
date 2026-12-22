"""在 RoboTwin 根目录离线执行保存的双臂指令，可选录制独立机位。"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from roz_dual.backend import start

ROOT = Path(__file__).resolve().parents[1] / "artifacts/acceptance/robotwin-clean-50"


class Movie:
    """只在离线回放增加相机。每 10 个物理步取一帧，首尾各停留约半秒。"""

    def __init__(self, env, path):
        import sapien

        self.env = env
        self.ticks = self.frames = 0
        sapien.render.set_camera_shader_dir("default")
        self.camera = env.scene.add_camera("replay", 1280, 720, np.deg2rad(47), 0.01, 10)
        pose = np.eye(4)
        pose[:3, 3] = [0.27, 0.74, 1.42]
        forward = np.array([0, -0.075, 0.91]) - pose[:3, 3]
        forward /= np.linalg.norm(forward)
        left = np.cross([0, 0, 1], forward)
        left /= np.linalg.norm(left)
        pose[:3, :3] = np.column_stack([forward, left, np.cross(forward, left)])
        self.camera.entity.set_pose(sapien.Pose(pose))
        self.writer = subprocess.Popen(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-n",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "1280x720",
                "-r",
                "25",
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "veryfast",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(path),
            ],
            stdin=subprocess.PIPE,
        )
        self.original = env.scene.step
        env.scene.step = self.step

    def capture(self, copies=1):
        import cv2

        self.env.scene.update_render()
        self.camera.take_picture()

        pixels = self.camera.get_picture("Color")
        frame = cv2.cvtColor(cv2.convertScaleAbs(pixels, alpha=255), cv2.COLOR_RGBA2RGB).tobytes()
        for _ in range(copies):
            self.writer.stdin.write(frame)
            self.frames += 1

    def step(self):
        self.original()
        self.ticks += 1
        if self.ticks % 10 == 0:
            self.capture()

    def close(self):
        self.env.scene.step = self.original
        self.writer.stdin.close()
        if self.writer.wait():
            raise RuntimeError("视频编码失败")


def replay(number, output):
    """严格使用记录中的实际种子，不选择替代初态。"""
    rows = json.loads((ROOT / "results.json").read_text())
    row = next(r for r in rows if r["number"] == number)
    raw = (ROOT / row["program"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["program_sha256"]:
        raise ValueError("程序哈希不一致")
    plan = json.loads(raw)
    if (
        any(row[k] != plan[k] for k in ("task", "seed", "number", "native"))
        or len(plan["steps"]) != row["steps"]
    ):
        raise ValueError("程序与成绩清单不匹配")
    if output and (output / row["video"]).exists():
        raise FileExistsError(output / row["video"])
    env = start(plan["task"], plan["seed"])
    movie = None
    error = 0.0
    try:
        if output:
            output.mkdir(parents=True, exist_ok=True)
            movie = Movie(env, output / row["video"])
            movie.capture(12)
        for step in plan["steps"]:
            env.take_action(np.asarray(step["qpos"]), action_type="qpos")
            actual = np.concatenate(
                [
                    getattr(env.robot, f"get_{side}_arm_real_jointState")()[:-1]
                    for side in ("left", "right")
                ]
            )
            if actual.shape != (12,) or not np.isfinite(actual).all():
                raise ValueError("关节反馈无效")
            error = max(
                error, float(np.max(np.abs(actual.astype(float).round(5) - step["feedback"])))
            )
        if movie:
            movie.capture(13)
    finally:
        try:
            if movie:
                movie.close()
        finally:
            env.close_env()
    report = dict(
        task=plan["task"],
        seed=plan["seed"],
        steps=env.take_action_cnt,
        native="PASS" if env.eval_success else "FAIL",
        max_joint_error=error,
        frames=movie.frames if movie else 0,
    )
    print(json.dumps(report), flush=True)
    if report["native"] != row["native"] or report["steps"] != row["steps"] or error > 1e-5:
        raise RuntimeError("回放与原记录不一致")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int, choices=range(1, 51))
    parser.add_argument("--video-dir", type=Path)
    args = parser.parse_args()
    replay(args.number, args.video_dir)
