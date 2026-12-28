"""开发模式下的仿真存档、恢复和分支一致性检查。"""

import copy
import math
import uuid

from roz.contracts import Check, Verdict
from roz.records.database import recovery_checks
from roz.records.store import digest
from roz.runtime.budget import BudgetExceeded


def close(a, b):
    """仿真器可能重算浮点派生量，布尔、文本和字段结构仍需精确相等。"""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    if isinstance(a, (float, int)) and not isinstance(a, bool):
        return isinstance(b, (float, int)) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)
    return a == b


class Checkpoints:
    def __init__(self, session):
        self.session = session

    def save(self, label=None):
        """保存环境、传感器随机状态和计划，预算留在会话。"""
        if label is not None and (
            not isinstance(label, str) or not label.strip() or len(label) > 128
        ):
            raise ValueError("checkpoint label must contain 1..128 characters")
        session = self.session
        with session.tool_lock:
            session.guard()
            cid = uuid.uuid4().hex[:12]
            state = session.backend.snapshot()
            value = {
                "id": cid,
                "label": label,
                "branch": session.branch,
                "backend": session.backend.name,
                "state": state,
                "digest": digest(state),
                "memory": copy.deepcopy(session.memory),
                "plan": copy.deepcopy(session.plan),
            }
            value["sensor_state"] = session.sensing.randomness.snapshot()
            value["sensor_digest"] = digest(value["sensor_state"])
            session.records.artifact(f"checkpoints/{cid}.json", value)
            session.event(
                "checkpoint",
                checkpoint=cid,
                label=label,
                **({"digest": value["digest"]} if session.access.privileged else {}),
            )
            return {
                "checkpoint": cid,
                **({"digest": value["digest"]} if session.access.privileged else {}),
            }

    def restore(self, cid, reflection):
        """写回前核验摘要，写回后比对完整状态。失败时锁住后续动作。"""
        session = self.session
        import json

        if (
            not isinstance(cid, str)
            or len(cid) != 12
            or any(c not in "0123456789abcdef" for c in cid)
        ):
            raise ValueError("invalid checkpoint id")
        if not isinstance(reflection, str) or not reflection.strip():
            raise ValueError("branch restore requires a failure reflection")
        if session.meta["phase"] == "evaluation":
            raise ValueError(
                "evaluation runs prohibit checkpoint retries; start a declared new run"
            )
        with session.tool_lock:
            if session.sealed or session.shutdown_requested.is_set():
                raise BudgetExceeded("sealed episode cannot be restored")
            if session.active is not None:
                raise ValueError("cannot restore an active program")
            if session.budget()["seconds_remaining"] <= 0:
                raise BudgetExceeded("wall-clock budget exhausted")
            value = json.loads((session.records.root / f"checkpoints/{cid}.json").read_text())
            if (
                value["backend"] != session.backend.name
                or digest(value["state"]) != value["digest"]
            ):
                raise ValueError("checkpoint backend or digest mismatch")
            if value.get("sensor_state") is not None and digest(value["sensor_state"]) != value.get(
                "sensor_digest"
            ):
                raise ValueError("checkpoint sensor-state digest mismatch")
            before_branch = session.branch
            checks = recovery_checks(session.records.database.path, before_branch, cid)
            session.healthy = False
            session.scene_revision += 1  # revisions never roll back with physics
            try:
                session.backend.restore(value["state"])
                if "sensor_state" in value:
                    session.sensing.randomness.restore(value["sensor_state"])
                    if digest(session.sensing.randomness.snapshot()) != value["sensor_digest"]:
                        raise RuntimeError("restored sensor RNG differs from checkpoint")
                restored = session.backend.snapshot()
                if not close(value["state"], restored):
                    raise RuntimeError(
                        "restored environment/controller/execution state differs from checkpoint"
                    )
                session.branch = "branch-" + uuid.uuid4().hex[:8]
                session.task_memory.fork(
                    value,
                    {
                        "branch": before_branch,
                        "reflection": reflection,
                        "checkpoint": cid,
                        "checks": checks,
                    },
                )
                # 保留旧轨迹作为历史证据。Motion.check 根据分支和版本返回 UNKNOWN。
                session.healthy = True
                session.task = Check(
                    Verdict.NOT_CHECKED, "restored branch requires a new task check"
                )
                session.cancelled.clear()
                session.sim_step = session.backend.observe().get("steps", session.sim_step)
                session.event(
                    "branch_started",
                    checkpoint=cid,
                    parent=before_branch,
                    source_branch=value["branch"],
                )
                # 恢复回执附带的刷新不应改变后续显式取图的噪声序列。
                sensor_state = session.sensing.randomness.snapshot()
                obs = session.observe()
                session.sensing.randomness.restore(sensor_state)
                session.event(
                    "restored",
                    checkpoint=cid,
                    parent=before_branch,
                    reflection=reflection,
                    consistency="PASS",
                    budget=session.budget(),
                )
                return {
                    "branch": session.branch,
                    "observation_event": obs["evidence_event"],
                    "obs_id": obs.get("obs_id"),
                    "consistency": "PASS",
                    "budget": session.budget(),
                }
            except Exception as error:
                session.healthy = False
                session.event(
                    "restore_failed",
                    checkpoint=cid,
                    consistency="FAIL",
                    error=str(error) if session.access.privileged else type(error).__name__,
                )
                if session.access.privileged:
                    raise
                raise RuntimeError("restore consistency failed; backend state uncertain") from None
            finally:
                session.persist()
