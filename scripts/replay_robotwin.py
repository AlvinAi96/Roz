"""在 RoboTwin 根目录离线执行保存的双臂指令，可选录制独立机位。"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from roz_dual.backend import RobotPort, score_final, start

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


def read_episode(folder):
    """只收已封存的在线轨迹。先完整核对下发次序与关节反馈，再启动仿真。"""
    row = json.loads((folder / "result.json").read_text())
    if (
        row.get("status") != "completed"
        or row.get("native") not in ("PASS", "FAIL")
        or row.get("end_reason") not in ("model_finish", "model_return", "step_limit")
        or type(row.get("seed")) is not int
        or type(row.get("steps")) is not int
        or row["steps"] <= 0
    ):
        raise ValueError("回合未封存或没有有效动作")
    raw = (folder / "events.jsonl").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if "events_sha256" in row and row["events_sha256"] != digest:
        raise ValueError("动作日志摘要不一致")
    steps = []
    action = None
    for line in raw.splitlines():
        event = json.loads(line)
        if "action" in event:
            if action is not None or event.get("before") != len(steps):
                raise ValueError("动作下发顺序不一致")
            action = np.asarray(event["action"], dtype=float)
            if action.shape != (14,) or not np.isfinite(action).all():
                raise ValueError("动作无效")
        elif "tracking" in event:
            if action is None:
                raise ValueError("反馈没有对应动作")
            feedback = np.asarray([event["tracking"][s]["joints"] for s in ("left", "right")])
            if feedback.shape != (2, 6) or not np.isfinite(feedback).all():
                raise ValueError("关节反馈无效")
            steps.append(dict(qpos=action, feedback=feedback.ravel()))
            action = None
    if action is not None or len(steps) != row["steps"]:
        raise ValueError("缺少动作或反馈")
    return dict(row, steps=steps, video="replay.mp4", trace_digest=digest)


def read_archive(number):
    """复现历史发布包，保留该包的原生终止协议。"""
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
    return dict(plan, video=row["video"])


def replay(number, output, *, run=None):
    """使用实际种子。新记录走在线同款端口，直到模型结束位置才读取原生结果。"""
    plan = read_episode(run) if run is not None else read_archive(number)
    if output and (output / plan["video"]).exists():
        raise FileExistsError(output / plan["video"])
    env = start(plan["task"], plan["seed"])
    movie = None
    error = 0.0
    try:
        port = RobotPort(env) if run is not None else None
        if output:
            output.mkdir(parents=True, exist_ok=True)
            movie = Movie(env, output / plan["video"])
            movie.capture(12)
        for step in plan["steps"]:
            if port is not None:
                if not port.remaining_steps:
                    raise RuntimeError("动作超过原生步数上限")
                port.submit(step["qpos"])
            else:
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
        native = (
            score_final(env, plan["end_reason"])
            if port is not None
            else "PASS"
            if env.eval_success
            else "FAIL"
        )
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
        native=native,
        max_joint_error=error,
        frames=movie.frames if movie else 0,
    )
    if run is not None:
        report.update(events_sha256=plan["trace_digest"], sealed_digest="events_sha256" in plan)
    print(json.dumps(report), flush=True)
    if report["native"] != plan["native"] or report["steps"] != len(plan["steps"]) or error > 1e-5:
        raise RuntimeError("回放与原记录不一致")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("number", type=int, nargs="?", choices=range(1, 51))
    source.add_argument("--run", type=Path, help="已结束的在线回合目录")
    parser.add_argument("--video-dir", type=Path)
    args = parser.parse_args()
    replay(args.number, args.video_dir, run=args.run)
