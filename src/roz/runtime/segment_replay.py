"""人工调试入口。只在新开发目录恢复现场并运行一段受限程序。"""

import json
import time
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.records.store import digest, evaluator_metadata, read_events
from roz.runtime.access import AccessPolicy
from roz.runtime.checkpoint import close
from roz.runtime.client import Client
from roz.runtime.ipc import SessionServer
from roz.runtime.session import Runtime
from roz.tools.perception.common.sam3 import Sam3
from roz.tools.perception.common.sensor_profile import DepthNoise


def load(path):
    return json.loads(path.read_text())


def restore(runtime, source, events, start, from_actions):
    backend = runtime.backend
    path = source / "private" / f"failure-{start['segment_no']:03d}.json"
    if path.is_file():
        receipt = load(path)
        state = receipt["snapshot"]
        if (
            digest(state) != receipt["sha256"]
            or state["backend"] != backend.name
            or state["submission_id"] != start["submission_id"]
            or state["number"] != start["segment_no"]
            or state["branch"] != start["branch"]
            or state["env_step"] != start["env_step"]
        ):
            raise ValueError("失败检查点摘要或来源对不上")
        backend.restore(state["state"])
        if not close(backend.snapshot(), state["state"]):
            raise ValueError("恢复后的仿真状态与快照不一致")
        runtime.sensing.randomness.restore(state["sensor_state"])
        return "checkpoint", 0
    if not from_actions:
        raise ValueError("该段没有已保存快照。旧记录可显式选择 --from-actions")
    if start["branch"] != "main":
        raise ValueError("旧记录的动作重建只支持主分支")
    count = 0
    for event in events:
        if event["id"] >= start["id"]:
            break
        if event["kind"] in ("action_error", "restored", "branch_started"):
            raise ValueError("前置记录含未知动作或分支恢复，无法可靠重建")
        if event["kind"] == "action":
            for _ in range(event["actual_steps"]):
                backend.step(event["action"])
                count += 1
    if count != start["env_step"]:
        raise ValueError("已确认的动作数与目标起点不一致")
    observation = runtime.access.observation(backend.observe(), runtime.meta["instruction"])
    last_action = next(
        (e for e in reversed(events) if e["id"] < start["id"] and e["kind"] == "action"), None
    )
    if last_action and any(
        not close(observation.get(key), last_action["observation"].get(key))
        for key in ("eef", "joints", "gripper_qpos")
    ):
        raise ValueError("重放后的本体状态与原观测不一致")
    return "confirmed_actions", count


def import_preconditions(runtime, events, segment, start):
    """旧画面证据只为已复原的起点校验，并在新记录里留下来源。"""
    past = {event["id"]: event for event in events if event["id"] < start["id"]}
    for predicate in segment["preconditions"]:
        if predicate.get("kind") not in ("region_valid", "stereo_valid"):
            continue
        previous_id = predicate.get("measurement_event")
        earlier = past.get(previous_id, {})
        measurement = earlier.get("measurement", {})
        if (
            earlier.get("env_step") != start["env_step"]
            or earlier.get("branch") != start["branch"]
            or measurement.get("status") != "PASS"
        ):
            continue
        event = runtime.event(
            "replay_measurement", source_event=previous_id, measurement=measurement
        )
        predicate["measurement_event"] = event["id"]
        runtime.sensing.measurements[event["id"]] = {
            **measurement,
            "branch": runtime.branch,
            "scene_revision": runtime.scene_revision,
            "evidence_event": event["id"],
        }


def replay(args):
    source = Path(args.source).resolve()
    output = Path(args.run).resolve()
    if output == source or source in output.parents or output.exists():
        raise ValueError("请选择原记录以外、尚不存在的调试目录")
    meta = evaluator_metadata(source / "run.json")
    if "seed" not in meta:
        raise ValueError("缺少原运行的初态来源")
    events, _ = read_events(source / "events.jsonl")
    start = next(
        (
            event
            for event in events
            if event["kind"] == "segment_started" and event.get("segment_no") == args.segment
        ),
        None,
    )
    if start is None or not any(event["kind"] == "run_finished" for event in events):
        raise ValueError("源记录须已经结束且包含该程序序号")
    segment = load(Path(args.request) if args.request else source / start["request"])
    limits = Limits(**meta["limits"])
    backend = create_backend(meta["backend"], meta["seed"], limits.actions)
    runtime = server = None
    try:
        runtime = Runtime(
            output,
            backend,
            limits,
            instruction=meta["instruction"],
            access=AccessPolicy(sensors=meta["information_access"]["sensors"]),
            sensor_noise=DepthNoise(**load(source / "private/sensor-profile.json")),
            segmenter=Sam3(args.sam3_socket) if args.sam3_socket else None,
            pyroki_socket=args.pyroki_socket,
            failure_checkpoints=True,
        )
        runtime.records.artifact(
            "private/provenance.json", {"seed": meta["seed"], "backend": meta["backend"]}
        )
        started = time.monotonic()
        method, prefix = restore(runtime, source, events, start, args.from_actions)
        runtime.sim_step = start["env_step"]
        receipt = {
            "source": str(source),
            "source_submission": start["submission_id"],
            "source_program": args.segment,
            "source_env_step": start["env_step"],
            "method": method,
            "prefix_actions": prefix,
            "restore_s": time.monotonic() - started,
            "revised": args.request is not None,
            "program_sha256": digest(segment["code"]),
        }
        runtime.event("segment_replay", **receipt)
        runtime.records.artifact("private/replay-source.json", receipt)
        runtime.observe()
        import_preconditions(runtime, events, segment, start)
        runtime.set_plan([{"id": segment["id"], "goal": segment.get("goal", "重跑指定程序")}])
        server = SessionServer(runtime, stop_host=lambda: None, standalone=False)
        runtime.session_path = server.path
        result = Client(server.path, timeout=limits.seconds + 15).call("execute", segment=segment)
        return {**receipt, "result": result}
    finally:
        if server is not None:
            server.close()
        if runtime is not None:
            runtime.finish("diagnostic")
        backend.close()
