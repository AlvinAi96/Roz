"""双臂策略桥。只传感知、机器人反馈和当前指令的执行情况。"""

import json
import os
import time
from pathlib import Path
from .base import claim_episode, public_observation, verify_capture
from .motion import Motion
from .geometry import calibration
from roz.runtime.checkpoint.record import receive
from roz.benchmarks.robodojo.checkpoint import capture


def eval_one_episode(TASK_ENV, model_client):
    # 上游在 take_action 内部也调用此方法。保留步数限制，结束后交回原生裁判。
    from unittest.mock import patch

    def exhausted():
        return TASK_ENV.take_action_cnt[0] >= TASK_ENV.step_lim

    if TASK_ENV.num_envs != 1:
        raise ValueError("仅支持单环境")
    with patch.object(TASK_ENV, "is_episode_end", new=exhausted):
        return _run(TASK_ENV, model_client)


def _run(TASK_ENV, model_client, *, motion=None):
    d = Path(os.environ["ROZ_DOJO_EPISODE_DIR"])
    import carb

    settings = carb.settings.get_settings()
    verify_capture(settings)
    print("ROZ_CAPTURE geometry_streaming=off material_sync=on camera_wait=on", flush=True)
    claim_episode(d)
    TASK_ENV.action_type = "joint"
    model_client.call(func_name="reset")
    m = motion if motion is not None else Motion(TASK_ENV)
    info = None
    frame = 0
    executed = 0 if motion is None else int(TASK_ENV.take_action_cnt[0])
    obs = None
    initial = None
    with (d / "execution.jsonl").open("x") as out:
        while not TASK_ENV.is_episode_end():
            if obs is None or info["executed"]:
                verify_capture(settings)
                start = time.monotonic()
                raw = TASK_ENV.get_obs()
                print(f"ROZ_GET_OBS {frame} {time.monotonic() - start:.6f}", flush=True)
                state = dict(raw["state"])
                for arm, pose in m.feedback().items():
                    state[arm + "_ee_pose"] = pose
                obs = public_observation(dict(vision=raw["vision"], state=state))
                if initial is None:
                    initial = obs["state"]
            frame += 1
            model_client.call(
                func_name="update_obs",
                obs=dict(
                    **obs,
                    feedback=info,
                    fingers=m.fingers(),
                    cal=calibration(TASK_ENV, m),
                    remaining=int(TASK_ENV.step_lim - executed),
                ),
            )
            cmd = model_client.call(func_name="get_action")
            while set(cmd) == {"preview"}:
                # 同一帧可比较多组目标。预检不推进仿真，也不产生动作回执。
                paths = m.preview(cmd["preview"], obs["state"])
                model_client.call(func_name="update_preview", obs=paths)
                cmd = model_client.call(func_name="get_action")
            if cmd == {"finish": True}:
                if not executed and motion is None:
                    raise RuntimeError("尚未执行动作")
                (d / "policy.finished").write_text(str(frame))
                break
            log = []
            receive(d, lambda: capture(m, d, frame, initial=initial, feedback=info))
            info = m.execute(cmd, obs["state"], log)
            executed += info["executed"]
            print(
                json.dumps(dict(frame=frame, command=cmd, report=info, steps=log)),
                file=out,
                flush=True,
            )
    model_client.call(func_name="trial_end")
