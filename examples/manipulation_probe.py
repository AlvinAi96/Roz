"""Host a development reference run on a registered joint-control profile."""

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
    p.add_argument("--backend", default="robosuite-stack-joint")
    p.add_argument("--seed", type=int, default=3)
    args = p.parse_args()
    runtime = create(
        parser().parse_args(
            [
                "host",
                "--run",
                args.run,
                "--backend",
                args.backend,
                "--seed",
                str(args.seed),
                "--seconds",
                "600",
            ]
        )
    )
    runtime.meta.update(
        agent="scripted RGB-D multi-profile integration policy", model_usage_coverage="not_used"
    )
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    status = "policy_error"
    try:
        env = dict(os.environ)
        env["PYTHONPATH"] = (
            str(Path(__file__).resolve().parents[1] / "src")
            + os.pathsep
            + env.get("PYTHONPATH", "")
        )
        policy = Path(__file__).resolve().parents[1] / "examples/reference/rgbd_manipulation.py"
        process = subprocess.Popen(
            [sys.executable, str(policy), "--run", str(runtime.records.root)],
            env=env,
            start_new_session=True,
        )
        code, timeout = wait_owned(process, runtime.budget()["seconds_remaining"])
        runtime.request_stop()
        with runtime.command_lock:
            check = runtime.check({"kind": "task_success"}, "task")
        status = "timeout" if timeout else "completed" if code == 0 else "policy_error"
        print(
            json.dumps(
                {
                    "run": str(runtime.records.root),
                    "execution_status": status,
                    "task": check["status"],
                    "actions": runtime.actions,
                    "confirmed": runtime.actions_confirmed,
                    "programs": runtime.programs,
                }
            )
        )
        return 0 if status == "completed" and check["status"] == "PASS" else 1
    finally:
        runtime.request_stop()
        runtime.finish(status)
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    raise SystemExit(main())
