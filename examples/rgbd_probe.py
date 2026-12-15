"""Reproducible integration probe, not a learned-agent or manipulation benchmark.

Run with a Robosuite environment: python examples/rgbd_probe.py --run runs/rgbd.
"""

import argparse
import json
from pathlib import Path

from roz.cli import parser
from roz.runtime.client import command
from roz.runtime.factory import create
from roz.runtime.transport import make_server, start_thread


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--run", required=True)
    options.add_argument("--seed", type=int, default=1)
    args = options.parse_args()
    config = parser().parse_args(
        [
            "host",
            "--run",
            args.run,
            "--backend",
            "robosuite-lift",
            "--seed",
            str(args.seed),
            "--seconds",
            "180",
        ]
    )
    runtime = create(config)
    runtime.meta["agent"] = "scripted two-camera RGB-D integration probe"
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    try:
        command(
            args.run,
            {
                "command": "plan",
                "stages": [
                    {"id": "sense", "goal": "measure red surface from fixed camera"},
                    {"id": "eye", "goal": "measure red surface from wrist camera"},
                ],
            },
        )
        results = []
        template = json.loads((Path(__file__).parent / "rgbd-inspect.json").read_text())
        for sid, camera in (("sense", "agentview"), ("eye", "robot0_eye_in_hand")):
            segment = {
                **template,
                "id": sid,
                "code": template["code"].replace("'agentview'", repr(camera)),
                "postconditions": [{"kind": "measurement_valid", "camera": camera, "color": "red"}],
            }
            result = command(args.run, {"command": "execute", "segment": segment})
            if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
                raise RuntimeError(f"RGB-D probe failed; inspect {runtime.records.root}")
            measured = result["subtask"]["evidence"]["checks"][0]["evidence"]
            results.append(
                {
                    "camera": camera,
                    "status": measured["status"],
                    "valid_points": measured["quality"]["valid_depth_points"],
                    "artifacts": measured["artifacts"],
                }
            )
        report = {
            "run": str(runtime.records.root),
            "cameras": results,
            "actions": runtime.actions,
            "programs": runtime.programs,
            "robot_task": "NOT_CHECKED; no manipulation attempted",
        }
        runtime.records.artifact("rgbd-probe.json", report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    main()
