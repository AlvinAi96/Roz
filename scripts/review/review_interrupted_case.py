#!/usr/bin/env python3
"""Conservative operator recovery of one orphaned, already-started case.

No policy replay, new model call or simulation action is introduced. Use the frozen
checkout on PYTHONPATH. An interrupted outer supervisor always makes the attempt
ineligible, even if the unchanged worker later records a native PASS.
"""

import argparse
import json
import os
import time
from pathlib import Path

from roz.eval.evidence import artifact_index
from roz.eval.plan import verify_plan
from roz.records.accounting import load_run_report
from roz.records.store import atomic_json, digest
from roz.runtime.processes import observe_owned, process_info, terminate_tree


def review(plan_path, case_id, worker_pid, started_at, driver_exit_code):
    import fcntl

    plan_path = Path(plan_path).resolve()
    root = plan_path.parent
    with (root / "execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan = verify_plan(plan_path)
        case = next(c for c in plan["cases"] if c["id"] == case_id)
        directory = root / "cases" / case_id
        if (
            not directory.is_dir()
            or (directory / "seal.json").exists()
            or (directory / "result.json").exists()
        ):
            raise ValueError("only an existing unsealed attempt can be reviewed")
        row = process_info(worker_pid)
        if row is None or row["parent"] != 1:
            raise ValueError("live orphan worker evidence is required")
        args = Path(f"/proc/{worker_pid}/cmdline").read_bytes().split(b"\0")
        expected = [
            b"-m",
            b"roz.eval.trial_worker",
            b"--plan",
            os.fsencode(plan_path),
            b"--case",
            case_id.encode(),
        ]
        if args[1:7] != expected:
            raise ValueError("PID is not the exact declared trial worker")
        if not isinstance(started_at, (int, float)) or not 0 < started_at <= time.time():
            raise ValueError("actual case start time required")
        deadline = started_at + plan["limits"]["seconds"]
        audit = {
            "case_id": case_id,
            "worker_pid": worker_pid,
            "worker_start_ticks": row["start"],
            "observed_parent": row["parent"],
            "review_started_at": time.time(),
            "case_started_at": started_at,
            "original_deadline": deadline,
            "driver_exit_code": driver_exit_code,
            "script_sha256": __import__("hashlib").sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope": "no replay or policy intervention; conservative failure due outer supervisor interruption",
        }
        atomic_json(directory / "interruption-review.json", audit)
        known = observe_owned(worker_pid)
        timed_out = False
        while True:
            current = process_info(worker_pid)
            if current is None or current["start"] != row["start"] or current["state"] == "Z":
                break
            known = observe_owned(worker_pid, known)
            if time.time() >= deadline:
                terminate_tree(worker_pid, known)
                timed_out = True
                break
            time.sleep(0.25)
        # Remove only still-live, start-time-verified descendants of this worker.
        terminate_tree(worker_pid, known)
        report = None
        try:
            report = load_run_report(directory / "run")
        except (OSError, ValueError, KeyError):
            pass
        audit.update(
            review_finished_at=time.time(),
            deadline_expired=timed_out,
            worker_receipt_available=(directory / "worker-result.json").is_file(),
        )
        atomic_json(directory / "interruption-review.json", audit)
        result = {
            "plan_id": plan["plan_id"],
            "case": case,
            "execution_status": "interrupted",
            "error": "outer driver exited "
            + str(driver_exit_code)
            + "; orphan reviewed without replay; see interruption-review.json",
            "task_status": report["task"]["status"] if report else "NOT_CHECKED",
            "report": report,
            "wall_s": time.time() - started_at,
            "eligible": False,
        }
        atomic_json(directory / "result.json", result)
        atomic_json(
            directory / "seal.json",
            {"result_hash": digest(result), "artifacts": artifact_index(directory)},
        )
        atomic_json(
            root / "execution-state.json",
            {"status": "reviewed_interruption", "case": case_id, "eligible": False},
        )
        return {
            "case": case_id,
            "execution_status": "interrupted",
            "task_status": result["task_status"],
            "eligible": False,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--worker-pid", type=int, required=True)
    parser.add_argument("--started-at", type=float, required=True)
    parser.add_argument("--driver-exit-code", type=int, required=True)
    a = parser.parse_args()
    print(
        json.dumps(review(a.plan, a.case, a.worker_pid, a.started_at, a.driver_exit_code)),
        flush=True,
    )
