import math
import os
import secrets
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

from roz.contracts import Check, Verdict
from roz.records.store import digest


def execute(runtime, segment):
    """宿主在程序退出后独立核对后置条件，分别记录两种结果。"""
    if not isinstance(segment, dict) or not isinstance(segment.get("code"), str):
        raise ValueError("segment needs Python code")
    if not isinstance(segment.get("id"), str) or not segment["id"]:
        raise ValueError("segment needs a stage id")
    stages = [stage for stage in runtime.plan if stage["id"] == segment["id"]]
    if len(stages) != 1:
        raise ValueError("segment id must identify an existing plan stage")
    visual = segment.get("visual_execution", False)
    if type(visual) is not bool or (visual and runtime.access.privileged):
        raise ValueError("视觉决策执行仅用于非特权仿真会话")
    for field in ("preconditions", "postconditions"):
        if not isinstance(segment.get(field), list) or not all(
            isinstance(p, dict) for p in segment[field]
        ):
            raise ValueError(f"{field} must be an explicit list of predicates")
        if any(
            p.get("role", "required") not in ("diagnostic", "confirm", "required")
            for p in segment[field]
        ):
            raise ValueError("检查 role 须为 diagnostic、confirm 或 required")
    if not visual and not segment["postconditions"]:
        raise ValueError("at least one host-checked postcondition required")
    timeout = float(segment.get("timeout_s", 120))
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_s must be positive and finite")
    estimate = segment.get("estimated_actions")
    if isinstance(estimate, bool) or not isinstance(estimate, int) or estimate < 0:
        raise ValueError("estimated_actions must be a nonnegative integer")
    runtime.guard(estimate)
    runtime.usage.require_program()
    runtime.active = segment["id"]
    pending = None
    try:
        submitted = runtime.event(
            "segment_submitted",
            stage=segment["id"],
            preconditions=segment["preconditions"],
            postconditions=segment["postconditions"],
            estimated_actions=estimate,
            timeout_s=timeout,
            visual_execution=visual,
        )
        submission_id = submitted["id"]
        pre = (
            []
            if visual
            else [
                runtime.check(p, submission_id=submission_id, timing="pre")
                for p in segment["preconditions"]
            ]
        )
        blockers = [
            predicate.get("role", "required")
            for predicate, check in zip(segment["preconditions"], pre)
            if not visual
            and predicate.get("role") != "diagnostic"
            and check["status"] != Verdict.PASS
        ]
        if blockers:
            decision = "confirm" if all(role == "confirm" for role in blockers) else "block"
            rejected = runtime.event(
                "segment_rejected",
                submission_id=submission_id,
                reason="preconditions not PASS",
                checks=pre,
                decision=decision,
            )
            return {
                "program": Check(
                    Verdict.NOT_CHECKED, "precondition gate rejected execution"
                ).json(),
                "subtask": Check(Verdict.NOT_CHECKED, "not executed").json(),
                "preconditions": pre,
                "decision": decision,
                "submission_id": submission_id,
                "evidence_event": rejected["id"],
            }
        # Preconditions may refer to the preceding stage's trajectory. Once
        # admitted, this program must produce its own trajectory evidence;
        # failing before motion must never borrow the old stage's PASS.
        runtime.motion.last_execution = None
        runtime.measurements.outcomes.clear()
        number = runtime.usage.start_program()
        folder = runtime.records.root / "artifacts/segments" / f"{number:03d}"
        folder.mkdir()
        runtime.records.artifact(f"artifacts/segments/{number:03d}/request.json", segment)
        (folder / "program.py").write_text(segment["code"])
        runtime.segment_token = secrets.token_urlsafe(32)
        runtime.visual_execution = visual
        allowed = runtime.interface.control.session_tools(
            runtime.access.json(), vla=runtime.vla_socket, learned=runtime.learning.models
        )

        env = {
            **os.environ,
            "ROZ_PROGRAM_TOOLS": ",".join(sorted(allowed)),
            "ROZ_SESSION": runtime.session_path,
            "ROZ_SEGMENT_TOKEN": runtime.segment_token,
            "ROZ_RESTRICTED": "0" if runtime.access.trusted_code else "1",
            "ROZ_TOOL_TIMEOUT": str(min(timeout, runtime.budget()["seconds_remaining"]) + 5),
        }
        # The worker changes cwd to its evidence folder. Resolve import paths
        # before that change so source checkouts work with PYTHONPATH=src too.
        paths = [str(Path(__file__).resolve().parents[3])]
        paths.extend(
            str(Path(p).resolve()) for p in env.get("PYTHONPATH", "").split(os.pathsep) if p
        )
        env["PYTHONPATH"] = os.pathsep.join(dict.fromkeys(paths))
        runtime.event(
            "segment_started",
            segment_no=number,
            submission_id=submission_id,
            request=f"artifacts/segments/{number:03d}/request.json",
            source_sha256=digest(segment["code"]),
            budget=runtime.budget(),
        )
        runtime.segment_no = number
        runtime.persist()
        pending = runtime.failure_checkpoints.capture(submission_id, number)
        started = time.monotonic()
        program = Check(Verdict.FAIL, "worker not started")
        logs = folder
        if not runtime.access.trusted_code:
            # 模型只读解释器明确写出的结果。解释器启动前的警告、崩溃和堆栈也要隔离。
            logs = runtime.records.root / "private" / "segments" / folder.name
            logs.mkdir(parents=True)
            for name in ("stdout.txt", "stderr.txt"):
                (folder / name).touch()
        try:
            with (
                (logs / "stdout.txt").open("w") as stdout,
                (logs / "stderr.txt").open("w") as stderr,
            ):
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "roz.runtime.segments.worker",
                        str(folder / "program.py"),
                    ],
                    env=env,
                    stdout=stdout,
                    stderr=stderr,
                    start_new_session=True,
                    cwd=folder,
                )
                runtime.active_process = process
                if runtime.shutdown_requested.is_set() or runtime.cancelled.is_set():
                    os.killpg(process.pid, signal.SIGKILL)
                try:
                    code = process.wait(timeout=min(timeout, runtime.budget()["seconds_remaining"]))
                    program = Check(
                        Verdict.PASS if code == 0 else Verdict.FAIL,
                        "Python worker exited",
                        {"exit_code": code},
                    )
                except subprocess.TimeoutExpired:
                    runtime.cancelled.set()
                    program = Check(Verdict.FAIL, "program deadline exceeded")
                finally:
                    # Also terminate descendants spawned by a completed program.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    runtime.active_process = None
        except Exception:
            runtime.records.artifact(
                f"private/segments/{number:03d}/host.json", {"traceback": traceback.format_exc()}
            )
            program = Check(Verdict.FAIL, "worker error")
        finally:
            with runtime.tool_lock:
                runtime.segment_token = None
                runtime.visual_execution = False
                # A cancelled loop stops between native simulator steps.
                runtime.cancelled.clear()
        post = (
            []
            if visual
            else [
                runtime.check(p, submission_id=submission_id, timing="post")
                for p in segment["postconditions"]
            ]
        )
        statuses = [
            check["status"]
            for predicate, check in zip(segment["postconditions"], post)
            if not visual and predicate.get("role") != "diagnostic"
        ]
        verdict = (
            Verdict.FAIL
            if Verdict.FAIL in statuses
            else Verdict.UNKNOWN
            if Verdict.UNKNOWN in statuses
            else Verdict.NOT_CHECKED
            if not statuses or Verdict.NOT_CHECKED in statuses
            else Verdict.PASS
        )
        subtask = Check(verdict, "host evaluated segment postconditions", {"checks": post})
        stages[0]["status"] = verdict
        entry = {
            "stage": segment["id"],
            "submission_id": submission_id,
            "branch": runtime.branch,
            "program": program.json(),
            "subtask": subtask.json(),
            "visual_execution": visual,
            "duration_s": time.monotonic() - started,
            "artifacts": f"artifacts/segments/{number:03d}",
            "budget": runtime.budget(),
        }
        if not runtime.access.trusted_code:
            entry["program_output"] = {
                name: (folder / (name + ".txt")).read_text(errors="replace")[-12000:]
                for name in ("stdout", "stderr")
                if (folder / (name + ".txt")).exists()
            }
        runtime.memory["history"].append(entry)
        if program.status != Verdict.PASS or (not visual and verdict != Verdict.PASS):
            runtime.memory["failures"].append(
                {
                    "branch": runtime.branch,
                    "stage": segment["id"],
                    "evidence": f"artifacts/segments/{number:03d}/result.json",
                }
            )
        runtime.records.artifact(f"artifacts/segments/{number:03d}/result.json", entry)
        finished = runtime.event("segment_finished", **entry)
        last_motion = runtime.motion.last_execution or {}
        motion_failed = last_motion.get(
            "scene_revision"
        ) == runtime.scene_revision and last_motion.get("status") in (Verdict.FAIL, Verdict.UNKNOWN)
        runtime.failure_checkpoints.complete(
            pending,
            failed=program.status != Verdict.PASS
            or (bool(statuses) and verdict != Verdict.PASS)
            or motion_failed,
        )
        pending = None
        # The source result artifact remains the canonical event payload. This
        # response/context pointer references its event without a circular hash.
        entry["evidence_event"] = finished["id"]
        observation = runtime.observe()
        if visual:
            entry["observation"] = observation
        return entry
    finally:
        with runtime.tool_lock:
            runtime.segment_token = None
            runtime.visual_execution = False
        if pending is not None:
            runtime.failure_checkpoints.complete(pending, failed=True)
        runtime.active = None
        runtime.segment_no = None
        runtime.cancelled.clear()
        runtime.persist()
