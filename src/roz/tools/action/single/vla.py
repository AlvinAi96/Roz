"""从当前帧请求 π₀.₅ 动作块，按预算执行并把会话交回调用者。"""

import time

from roz.runtime.budget import BudgetExceeded
from roz.runtime.client import Client, SessionError
from roz.tools.action.single.vla_action import convert
from roz.tools.action.single.vla_protocol import (
    CAMERAS,
    MODEL,
    NORMALIZATION,
    REVISION,
    WEIGHTS,
    action_rows,
    encode_image,
    instruction_text,
    proprioception,
)


def capture_input(session, instruction):
    """同一次工具调用内采集两帧，确认动作和分支未变化。"""
    version = (session.scene_revision, session.branch, session.sim_step)
    images = []
    references = []
    for camera in CAMERAS:
        frame = session.sensing.capture(camera, resolution=256)
        if frame["status"] != "PASS":
            raise ValueError("当前相机不可用")
        oid = frame["obs_id"]
        if (frame["scene_revision"], frame["branch"], frame["env_step"]) != version:
            raise ValueError("双相机帧与会话状态不一致")
        images.append(encode_image(session.sensing.captures[oid]["rgb"]))
        references.append(oid)
    obs = observe(session)
    if obs.get("steps") != version[2]:
        raise ValueError("机器人状态与图像不同步")
    state = proprioception(obs)
    return references, dict(
        main_rgb=images[0],
        wrist_rgb=images[1],
        state=state,
        instruction=instruction,
        seed=(session.vla_seed + session.sim_step) % (2**32),
    )


def observe(session):
    return session.access.observation(session.backend.observe(), session.meta["instruction"])


def infer(session, instruction):
    references, request = capture_input(session, instruction)
    started = time.monotonic()
    available = session.budget()["seconds_remaining"]
    session.guard(1)
    called = session.event(
        "vla_inference_started",
        obs_ids=references,
        state=request["state"],
        instruction=instruction,
        seed=request["seed"],
    )
    try:
        reply = Client(session.vla_socket, timeout=min(120, available)).call("predict", **request)
        if not isinstance(reply, dict) or not isinstance(reply.get("source"), dict):
            raise ValueError("推理回执格式无效")
        source = reply["source"]
        if any(
            source.get(k) != v
            for k, v in dict(
                model=MODEL, revision=REVISION, sha256=WEIGHTS, norm_stats_blob=NORMALIZATION
            ).items()
        ):
            raise ValueError("推理服务返回的权重身份与指定版本不同")
        actions = action_rows(reply["actions"])
        peak = reply.get("device_peak_allocated_bytes")
        if peak is not None and (type(peak) is not int or peak < 0):
            raise ValueError("推理显存用量回执无效")
    except (KeyError, TypeError, ValueError, SessionError, OSError) as exc:
        session.event(
            "vla_inference_failed",
            request_event=called["id"],
            elapsed_s=time.monotonic() - started,
            error=type(exc).__name__,
        )
        raise
    event = session.event(
        "vla_inference",
        request_event=called["id"],
        obs_ids=references,
        source=source,
        actions=actions,
        elapsed_s=time.monotonic() - started,
        device_peak_allocated_bytes=peak,
    )
    return event["id"], actions


class StepLimitReached(RuntimeError):
    """已到公开的环境步数上限。"""


def check_step_limit(session):
    """LIBERO 的 done 等于成功谓词。步数上限只查公开的计数。"""
    observation = observe(session)
    if observation["steps"] >= observation["horizon"]:
        raise StepLimitReached
    return observation


def run_vla(session, instruction, max_steps=15):
    """只依据可见观测执行任务动作，不读取奖励、物体坐标或成功状态。"""
    instruction = instruction_text(instruction)
    if type(max_steps) is not int or not 1 <= max_steps <= 300:
        raise ValueError("max_steps 需要 1 到 300 的整数")
    from roz.envs.registry import supports_vla

    if not session.vla_socket or not supports_vla(session.backend.name):
        return dict(status="UNKNOWN", reason="当前 LIBERO 会话没有配置 VLA 服务", actual_steps=0)
    if session.active is None:
        return dict(status="FAIL", reason="VLA 动作需由分段程序提交", actual_steps=0)
    start = session.actions_confirmed
    calls = []
    status = "PASS"
    reason = "达到本段动作上限"
    try:
        while session.actions_confirmed - start < max_steps:
            check_step_limit(session)
            session.guard(1)
            event, actions = infer(session, instruction)
            calls.append(event)
            for index, raw in enumerate(actions):
                if session.actions_confirmed - start == max_steps:
                    break
                obs = check_step_limit(session)
                session.guard(1)
                prediction = convert(session, raw, obs)
                session.event(
                    "vla_conversion", inference_event=event, index=index, raw=raw, **prediction
                )
                if prediction["action"] is None:
                    raise ValueError(prediction["reason"])
                session.guard(1)
                session._step(prediction["action"])
    except StepLimitReached:
        reason = "达到环境步数上限"
    except BudgetExceeded:
        status, reason = "UNKNOWN", "宿主停止、剩余预算不足或已封存"
    except (ValueError, KeyError, TypeError, SessionError, OSError):
        status, reason = "UNKNOWN", "推理服务、观测输入或动作转换异常"
    except RuntimeError:
        status, reason = "UNKNOWN", "动作回执不完整，先核对会话健康状态"
    # 停止后始终丢弃尚未执行的动作。只有健康、未封存的会话允许补采观测。
    latest = session.observe() if session.healthy and not session.sealed else None
    result = dict(
        status=status,
        reason=reason,
        actual_steps=session.actions_confirmed - start,
        inference_events=calls,
        observation=latest,
        obs_id=latest.get("obs_id") if latest else None,
        budget=session.budget(),
    )
    event = session.event("vla_finished", result=result)
    return {**result, "evidence_event": event["id"]}
