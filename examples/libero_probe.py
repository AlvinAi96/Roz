"""Canonical LIBERO integration host; reference targets are privileged state."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from roz.cli import parser
from roz.runtime.client import command
from roz.runtime.factory import create
from roz.runtime.processes import wait_owned
from roz.runtime.transport import make_server, start_thread


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()
    runtime = create(
        parser().parse_args(
            [
                "host",
                "--run",
                args.run,
                "--backend",
                "libero-tomato",
                "--seed",
                str(args.seed),
                "--seconds",
                "600",
            ]
        )
    )
    runtime.meta.update(
        agent="scripted privileged-state canonical LIBERO integration",
        model_usage_coverage="not_used",
        measurement_access="native object and basket-region state; not a visual or LLM benchmark",
    )
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    status = "policy_error"
    try:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        path = Path(__file__).resolve().parents[1] / "examples/reference/libero_tomato.py"
        process = subprocess.Popen(
            [sys.executable, str(path), "--run", str(runtime.records.root)],
            env=env,
            start_new_session=True,
        )
        code, timeout = wait_owned(process, runtime.budget()["seconds_remaining"])
        runtime.request_stop()
        with runtime.command_lock:
            task = runtime.check({"kind": "task_success"}, "task")
        status = "timeout" if timeout else "completed" if code == 0 else "policy_error"
        print(
            json.dumps(
                {
                    "run": str(runtime.records.root),
                    "execution_status": status,
                    "task": task["status"],
                    "actions": runtime.actions,
                    "programs": runtime.programs,
                }
            )
        )
        return 0 if status == "completed" and task["status"] == "PASS" else 1
    finally:
        runtime.request_stop()
        runtime.finish(status)
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    raise SystemExit(main())
