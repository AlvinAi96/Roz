"""启动并监督一个用例，保留其独立动作账单与封存证据。"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from roz.eval.evidence import artifact_index
from roz.eval.plan import verify_plan
from roz.eval.schedule import slot_for
from roz.records.accounting import load_run_report
from roz.records.store import atomic_json, digest
from roz.runtime.client import cleanup_socket
from roz.runtime.processes import terminate_tree, wait_owned


def supervise(plan_path, plan, case, cancelled):
    directory = plan_path.parent / "cases" / case["id"]
    index, slot = slot_for(plan, case)
    if cancelled.is_set():
        return "interrupted"
    started_at = time.time()
    directory.mkdir()
    started = time.monotonic()
    status = "startup_error"
    error = None
    process = None
    try:
        verify_plan(plan_path)
        env = dict(os.environ)
        for key, value in plan["fingerprint"]["environment"].items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        env.update(slot["render_env"])
        source_path = str(Path(__file__).resolve().parents[2])
        existing_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = source_path + (os.pathsep + existing_path if existing_path else "")
        with (
            (directory / "stdout.txt").open("w") as stdout,
            (directory / "stderr.txt").open("w") as stderr,
        ):
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "roz.eval.trial_worker",
                    "--plan",
                    str(plan_path),
                    "--case",
                    case["id"],
                ],
                env=env,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
            )
            code, timed_out = wait_owned(
                process,
                max(0.001, plan["limits"]["seconds"] - (time.monotonic() - started)),
                cancelled=cancelled.is_set,
            )
            if cancelled.is_set() and not (directory / "worker-result.json").exists():
                status = "interrupted"
            elif timed_out:
                status = "timeout"
            else:
                worker_path = directory / "worker-result.json"
                if worker_path.exists():
                    worker = json.loads(worker_path.read_text())
                    status = worker["execution_status"]
                    error = worker.get("error")
                else:
                    status = "worker_error"
                    error = "trial worker did not produce a terminal receipt"
        verify_plan(plan_path)
    except KeyboardInterrupt:
        if process is not None and process.poll() is None:
            terminate_tree(process.pid)
            process.wait()
        raise
    except (ValueError, OSError, KeyError) as failure:
        status = "protocol_error"
        error = str(failure)
        if process is not None and process.poll() is None:
            terminate_tree(process.pid)
            process.wait()
    finally:
        cleanup_socket(directory / "run")
    try:
        report = load_run_report(directory / "run")
    except (OSError, ValueError, KeyError):
        report = None
    result = {
        "plan_id": plan["plan_id"],
        "case": case,
        "started_at": started_at,
        "slot": index,
        "device": slot["device"],
        "execution_status": status,
        "error": error,
        "task_status": report["task"]["status"] if report else "NOT_CHECKED",
        "report": report,
        "wall_s": time.monotonic() - started,
        "eligible": status == "completed",
    }
    atomic_json(directory / "result.json", result)
    atomic_json(
        directory / "seal.json",
        {"result_hash": digest(result), "artifacts": artifact_index(directory)},
    )
    return status
