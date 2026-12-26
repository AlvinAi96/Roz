"""Fit a small CPU controller and verify its closed-loop execution contract.

Synthetic scripted labels, not robot demonstrations; no language understanding,
VLA, model service request or task-performance claim.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from roz.cli import parser
from roz.envs.registry import PROFILES
from roz.records.store import atomic_json
from roz.runtime.client import command
from roz.runtime.factory import create
from roz.runtime.transport import make_server, start_thread
from roz.tools.action.single.learned import fit


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--backend", default="robosuite-lift")
    p.add_argument("--seed", type=int, default=4)
    args = p.parse_args()
    native = args.backend != "tabletop"
    if native and (args.backend not in PROFILES or PROFILES[args.backend].controller != "OSC_POSE"):
        raise ValueError("learned Cartesian smoke requires tabletop or native OSC_POSE")
    root = Path(args.run).resolve()
    if root.exists():
        raise ValueError("use a new run directory")
    root.mkdir(parents=True)
    rng = np.random.default_rng(91)
    rows = []
    for _ in range(256):
        error = rng.uniform(-0.025, 0.025, 3).tolist()
        grip = float(rng.choice([-1, 1]))
        action = (
            [value * (20 if native else 0.8) for value in error]
            + ([0.0, 0.0, 0.0] if native else [])
            + [grip]
        )
        rows.append({"error_xyz": error, "gripper": grip, "action": action})
    dataset = root / "synthetic-teacher.json"
    atomic_json(
        dataset,
        {
            "source": "synthetic scripted Cartesian feedback labels; not robot demonstrations",
            "examples": rows,
        },
    )
    model_path = root / "trained-controller.json"
    fit(dataset, model_path, "linear-reach", [args.backend])
    config = parser().parse_args(
        [
            "host",
            "--run",
            str(root),
            "--backend",
            args.backend,
            "--seed",
            str(args.seed),
            "--seconds",
            "300",
            "--learned-policy",
            str(model_path),
        ]
    )
    runtime = create(config)
    runtime.meta.update(
        agent="scripted learned-controller integration smoke",
        model_usage_coverage="not_used",
        model_usage_scope="external generative model calls; local learned inference recorded separately",
    )
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    status = "policy_error"
    try:
        command(
            root,
            {
                "command": "plan",
                "stages": [
                    {"id": "settle", "goal": "open and settle"},
                    {"id": "reach", "goal": "verify bounded learned goal reach"},
                ],
            },
        )
        observed = command(root, {"command": "observe"})["observation"]
        zero = [0.0] * (observed["action_dim"] - 1) + [-1.0]
        initial = command(
            root,
            {
                "command": "execute",
                "segment": {
                    "id": "settle",
                    "code": f"step({zero!r},repeat=15)",
                    "preconditions": [],
                    "postconditions": [
                        {"kind": "eef_at", "position": observed["eef"], "tolerance": 0.03}
                    ],
                    "estimated_actions": 15,
                    "timeout_s": 30,
                },
            },
        )
        if initial["subtask"]["status"] != "PASS":
            raise RuntimeError("settling failed")
        current = command(root, {"command": "observe"})["observation"]["eef"]
        target = [value + delta for value, delta in zip(current, [0.015, -0.01, 0.015])]
        result = command(
            root,
            {
                "command": "execute",
                "segment": {
                    "id": "reach",
                    "code": f"result=execute_learned_policy('linear-reach','reach the supplied small target',{target!r},max_steps=60)",
                    "preconditions": [],
                    "postconditions": [{"kind": "eef_at", "position": target, "tolerance": 0.006}],
                    "estimated_actions": 60,
                    "timeout_s": 60,
                },
            },
        )
        task = command(root, {"command": "check"})
        status = (
            "completed"
            if result["program"]["status"] == "PASS" and result["subtask"]["status"] == "PASS"
            else "policy_error"
        )
        report = {
            "run": str(root),
            "execution_status": status,
            "learned_goal": result["subtask"]["status"],
            "robot_task": task["status"],
            "actions": runtime.actions,
            "programs": runtime.programs,
            "training_source": "synthetic scripted labels; not task demonstration evidence",
        }
        atomic_json(root / "learned-probe.json", report)
        print(json.dumps(report, ensure_ascii=False))
        return 0 if status == "completed" else 1
    finally:
        runtime.request_stop()
        runtime.finish(status)
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    raise SystemExit(main())
