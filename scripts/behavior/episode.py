"""运行单次隔离评测，仅宿主接触抓取判定。"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import imageio_ffmpeg
import numpy as np
from roz.benchmarks.behavior.single_env import Adapter as BehaviorAdapter
from cap_harness.validation.evaluators.behavior_pickup import (
    BehaviorPickupWitness,
    _grasp_state_is_true,
)
from roz.agent.provider import ProductClient
from roz.records.pricing import costs
from roz.benchmarks.behavior.bridge import CAMERAS, Bridge
from roz.runtime.policy import Policy
from roz.benchmarks.behavior.adapter import INTERFACE
from protocol import LIMITS, MODEL, SMOKE_SEED, STEPS, TASKS, plan, read, save, sha


class Witness(BehaviorPickupWitness):
    def held_by(self):
        # 传感器异常时中止，避免误判为未抓到。
        for arm in self._robot.arm_names:
            if _grasp_state_is_true(self._robot.is_grasping(arm=arm, candidate_obj=self._target)):
                return str(arm)


class Recorder:
    def __init__(self, root):
        self.root = root
        self.count = 0
        self.error = None
        self.ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        self.video = root / "rollout.mp4"
        self.steps = (root / "steps.jsonl").open("x", buffering=1)
        self.proc = None

    def frame(self, obs):
        head, left, right = [obs.cameras[k].rgb for k in CAMERAS]
        frame = np.hstack((head, np.vstack((left[::2, ::2], right[::2, ::2]))))
        if frame.shape != (512, 768, 3) or frame.dtype != np.uint8:
            raise ValueError("RGB format")
        self.proc.stdin.write(frame.tobytes())

    def on_reset(self, obs, record):
        save(self.root / "reset.json", record)
        self.proc = subprocess.Popen(
            [
                self.ffmpeg,
                "-loglevel",
                "error",
                "-nostdin",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "768x512",
                "-r",
                "5",
                "-i",
                "pipe:0",
                "-c:v",
                "libx264",
                "-threads",
                "3",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(self.video),
            ],
            stdin=subprocess.PIPE,
        )
        self.frame(obs)

    def before_step(self, action):
        if self.error or self.count >= STEPS:
            self.error = self.error or "step limit"
            raise RuntimeError(self.error)

    def after_step(self, action, result):
        try:
            if not result.ok:
                raise RuntimeError(str(result.error))
            self.count += 1
            self.witness.after_step(action, result)
            actual = self.robot.robot.get_joint_positions()
            if hasattr(actual, "detach"):
                actual = actual.detach().cpu()
            record = dict(
                step=self.count,
                arms={
                    k: dict(target=v.target.tolist(), gripper=v.gripper_position)
                    for k, v in action.arms.items()
                },
                applied=self.robot._q_target.tolist(),
                observed=np.asarray(actual).tolist(),
            )
            print(json.dumps(record, allow_nan=False), file=self.steps)
            if self.count % 6 == 0:
                self.frame(result.observation)
        except Exception as e:
            self.error = str(e)
            raise

    def close(self):
        self.steps.close()
        if self.proc:
            self.proc.stdin.close()
            if self.proc.wait(timeout=60):
                raise RuntimeError("video encoding")
            subprocess.run(
                [self.ffmpeg, "-v", "error", "-xerror", "-i", str(self.video), "-f", "null", "-"],
                check=True,
                timeout=90,
            )


def policy(bridge):
    client = ProductClient(model_config=MODEL)
    # 临时账号配置只放在用户私有运行目录。
    old = tempfile.tempdir
    try:
        tempfile.tempdir = os.environ["XDG_RUNTIME_DIR"]
        client.open()
        tempfile.tempdir = old
        session = Policy(INTERFACE, bridge.handle, bridge.root)
        info = client.run(
            bridge.robot.metadata.language,
            session.instructions,
            [session.tool],
            session.handle,
            timeout=LIMITS["seconds"],
            max_tools=INTERFACE.limit,
            initial_observation=True,
        )
        info["policy_mode"] = session.mode
        save(bridge.root / "policy.json", info)
        if (
            info["status"] != "completed"
            or info["error"]
            or info["protocol_violation"]
            or info["model"] != MODEL["model"]
            or info["reasoning_effort"] != MODEL["model_reasoning_effort"]
        ):
            raise RuntimeError("invalid policy session")
        try:
            save(bridge.root / "estimated_cost.json", costs(info))
        except (KeyError, ValueError, TypeError):
            pass
    finally:
        tempfile.tempdir = old
        client.close()


def main(root, task, seed, mode):
    start = time.monotonic()
    frozen = root.parent / "plan.json"
    case = dict(task=task, seed=seed)
    if (
        read(frozen) != plan()
        or task not in TASKS
        or (case not in plan()["cases"] if mode == "formal" else seed != SMOKE_SEED)
    ):
        raise ValueError("plan mismatch")
    # 在 Kit 增加内置模块路径之前初始化同一版本的 Warp，避免混用两个版本的 APIC。
    import warp

    warp.init()
    # cuRobo 仍从旧命名空间查询设备。新 Warp 已将相同函数移至顶层。
    if not hasattr(warp, "torch"):
        from types import SimpleNamespace

        warp.torch = SimpleNamespace(device_from_torch=warp.device_from_torch)
    rec = Recorder(root)
    robot = rec.robot = BehaviorAdapter(
        run_observer=rec,
        gpu_id=int(os.environ["OMNIGIBSON_GPU_ID"]),
        data_root=os.environ["OMNIGIBSON_DATA_PATH"],
    )
    try:
        import faulthandler

        print("reset begin", task, seed, flush=True)
        faulthandler.dump_traceback_later(180, repeat=True)
        try:
            robot.reset(task, seed)
        finally:
            faulthandler.cancel_dump_traceback_later()
        print("reset complete", flush=True)
        rec.witness = Witness(task, robot.native_env, target_scope=robot.metadata.target_scope)
        (root / "commands.jsonl").touch(exist_ok=False)
        bridge = Bridge(robot, rec, root)
        if mode == "smoke":
            for op in [{}, {"pixels": [[0, 256, 256]]}, {"left": 0}, {"left": 1}]:
                reply, data = bridge.handle("robot", dict(goal="check", program=json.dumps(op)))
                if not reply["success"] or not data.get("accepted", True):
                    raise RuntimeError(data)
                if "left" in op and abs(data["left"]["opening"] - op["left"]) > 0.1:
                    raise RuntimeError("空载夹爪开合自检失败")
            print("planner warmup", flush=True)
            robot.planner()._generator_for()
            print("planner ready", flush=True)
            base = list(robot.get_base_pose())
            base[2] = float(base[2]) + 0.18
            reply, data = bridge.handle(
                "robot", dict(goal="check base", program=json.dumps({"base": base}))
            )
            if not reply["success"] or not data["accepted"] or not data["executed"]:
                raise RuntimeError(data)
            # 在开发场景中验证末端小幅位移，防止规划器空转后误入正式批次。
            for label in ["left", "right"]:
                goal = bridge.state()[label]["eef"]
                goal[0] += 0.055
                reply, data = bridge.handle(
                    "robot", dict(goal="check arm", program=json.dumps({label: goal}))
                )
                if not data.get("accepted") or not data.get("executed"):
                    raise RuntimeError("arm test failed: " + label)
        else:
            policy(bridge)
        if rec.error:
            raise RuntimeError(rec.error)
        if not rec.count:
            robot.step(robot._hold_action())
        if not rec.count or rec.error:
            raise RuntimeError("no valid steps")
        rec.frame(robot.get_observation())
        save(root / "witness.json", rec.witness.evidence())
    finally:
        rec.close()
        robot.close()
    names = ["reset.json", "rollout.mp4", "witness.json", "commands.jsonl", "steps.jsonl"]
    if mode != "smoke":
        names.append("policy.json")
    save(
        root / "result.json",
        dict(
            case=case,
            plan=sha(frozen),
            status="completed" if mode == "formal" else mode,
            model=None if mode == "smoke" else MODEL,
            steps=rec.count,
            success=rec.witness.success,
            wall_s=time.monotonic() - start,
            files={n: sha(root / n) for n in names},
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4])
