"""宿主保存动作前的物理状态和可见证据。调试从共同的 Branch 入口进入。"""

import json
import time

from roz.contracts import Limits
from roz.envs import create_backend
from roz.records.store import evaluator_metadata, read_events
from roz.runtime.access import AccessPolicy
from roz.runtime.checkpoint import close
from roz.runtime.ipc import SessionServer
from roz.runtime.checkpoint.evidence import references, restore_evidence
from roz.runtime.session import Runtime
from roz.tools.perception.common.sam3 import Sam3
from roz.tools.perception.common.sensor_profile import DepthNoise

from .adapter import interface
from .policy import Bridge


def capture(runtime):
    return (
        runtime.sim_step,
        runtime.limits.actions,
        {
            "backend": runtime.backend.name,
            "state": runtime.backend.snapshot(),
            "random": runtime.sensing.randomness.snapshot(),
            "visual": references(runtime),
            "plans": runtime.motion.plans,
            "revision": runtime.scene_revision,
            "branch": runtime.branch,
            "event": runtime.records.sequence,
            "budget": runtime.budget(),
        },
    )


def _restore(runtime, branch, events):
    saved, ticket = branch.state, branch.ticket
    left = ticket["seconds_left"]
    budget = saved["budget"]
    step = ticket["step"]
    if (
        saved["backend"] != runtime.backend.name
        or saved["branch"] != runtime.branch
        or ticket["steps_limit"] != runtime.limits.actions
        or not 0 < saved["event"] <= len(events)
        or events[saved["event"] - 1]["id"] != saved["event"]
        or budget["actions_used"] != step
        or budget["actions_confirmed"] != step
        or budget["actions_remaining"] != runtime.limits.actions - step
        or budget["reserve"] != runtime.limits.reserve
        or not 0 <= budget["programs_used"] <= runtime.limits.programs
        or not 0 < budget["seconds_remaining"] <= runtime.limits.seconds
    ):
        raise ValueError("动作前的场景或剩余预算不符")
    runtime.backend.restore(saved["state"])
    if not close(runtime.backend.snapshot(), saved["state"]):
        raise ValueError("恢复后的状态和原快照不符")
    runtime.sensing.randomness.restore(saved["random"])
    runtime.scene_revision = saved["revision"]
    runtime.sim_step = step
    runtime.motion.plans = saved["plans"]
    start = dict(env_step=step, id=saved["event"] + 1, branch=runtime.branch)
    restore_evidence(runtime, branch.source.root, events, start, saved["visual"])
    runtime.usage.actions = runtime.usage.actions_confirmed = step
    runtime.usage.programs = budget["programs_used"]
    ticket["seconds_left"] = min(left, budget["seconds_remaining"])
    runtime.usage.started = time.monotonic() - (runtime.limits.seconds - ticket["seconds_left"])


def replay(branch):
    source = branch.source.root
    meta = evaluator_metadata(source / "run.json")
    events, _ = read_events(source / "events.jsonl")
    access = meta["information_access"]
    if not any(e["kind"] == "run_finished" for e in events) or any(
        access.get(key) for key in ("privileged", "task_prior", "trusted_code")
    ):
        raise ValueError("仅可调试已结束、未使用额外信息的回合")
    limits = Limits(**meta["limits"])
    backend = create_backend(meta["backend"], meta["seed"], limits.actions)
    runtime = server = None
    try:
        runtime = Runtime(
            branch.out,
            backend,
            limits,
            instruction=meta["instruction"],
            access=AccessPolicy(sensors=access["sensors"]),
            sensor_noise=DepthNoise(
                **json.loads((source / "private/sensor-profile.json").read_bytes())
            ),
            segmenter=Sam3(branch.sam3_socket) if branch.sam3_socket else None,
            pyroki_socket=branch.pyroki_socket,
        )
        _restore(runtime, branch, events)
        server = SessionServer(runtime, stop_host=lambda: None, standalone=False)
        runtime.records.artifact("host.json", {"session": server.path})
        bridge = Bridge(branch.out)
        # 从程序中间恢复时，首项已经记过一次程序用量。
        bridge.first = branch.ticket["position"] == 1
        return branch.run(
            interface(access), bridge, lambda: runtime.actions, before=runtime.budget()
        )
    finally:
        if server is not None:
            server.close()
        if runtime is not None:
            runtime.finish("diagnostic")
        backend.close()
