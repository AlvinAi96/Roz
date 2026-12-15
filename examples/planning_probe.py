"""RGB-D -> grasp proposal -> IK/path -> joint tracking -> native verification.

Scripted integration policy, not an LLM or held-out benchmark. Object targets
come from camera surfaces; planning and final checks use privileged simulation.
"""

import argparse
import json
import sys
from pathlib import Path

from roz.cli import parser
from roz.runtime.client import command
from roz.runtime.factory import create
from roz.runtime.transport import make_server, start_thread

MOVE = """
def move(position, quaternion=None, grip=-1):
    solution = solve_ik(position, quaternion)
    if solution['status'] != 'PASS':
        raise RuntimeError('IK: '+str(solution))
    path = plan_joint_path(solution['joints'])
    if path['status'] != 'PASS':
        raise RuntimeError('path: '+str(path))
    feedback = execute_joint_path(path['plan_id'], gripper=grip, max_steps=300)
    if feedback['status'] != 'PASS':
        raise RuntimeError('tracking: '+str(feedback))
    return feedback
"""

SENSE = """
view = capture('robot0_eye_in_hand')
proposals = propose_grasps(view['capture_id'], 'red')
if proposals['status'] != 'PASS' or not proposals['candidates']:
    raise RuntimeError('grasp proposal: '+str(proposals))
# Choose the least wrist rotation among explicit candidate priors. Robot
# orientation is proprioception; no simulator object coordinate is read.
orientation = observe()['observation']['eef_quaternion_wxyz']
candidate = min(proposals['candidates'], key=lambda c: 1-abs(sum(a*b for a,b in zip(orientation,c['quaternion_wxyz']))))
"""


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
            "robosuite-lift-joint",
            "--seed",
            str(args.seed),
            "--seconds",
            "600",
        ]
    )
    runtime = create(config)
    runtime.meta["agent"] = "scripted RGB-D and motion planning integration policy"
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    results = []
    try:
        command(
            args.run,
            {
                "command": "plan",
                "stages": [
                    {"id": sid, "goal": goal}
                    for sid, goal in (
                        ("open", "open and settle the gripper"),
                        ("approach", "observe and plan an approach above red surface"),
                        ("descend", "reobserve and plan a grasp pose"),
                        ("grasp", "close and verify two-finger grasp"),
                        ("lift", "plan and track a lift with attached payload"),
                    )
                ],
            },
        )

        def submit(sid, code, post, estimated, pre=None):
            result = command(
                args.run,
                {
                    "command": "execute",
                    "segment": {
                        "id": sid,
                        "code": code,
                        "preconditions": pre or [],
                        "postconditions": post,
                        "estimated_actions": estimated,
                        "timeout_s": 120,
                    },
                },
            )
            results.append(result)
            if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
                raise RuntimeError(f"{sid} failed; inspect {runtime.records.root}")
            return result

        initial = runtime.backend.observe()["eef"]
        submit(
            "open",
            "step([0,0,0,0,0,0,0,-1], repeat=15)",
            [{"kind": "eef_at", "position": initial, "tolerance": 0.03}],
            15,
        )
        submit(
            "approach",
            MOVE
            + SENSE
            + "result = move(candidate['approach_position'], candidate['quaternion_wxyz'])",
            [{"kind": "trajectory_complete"}],
            300,
        )
        checkpoint = command(args.run, {"command": "checkpoint"})
        submit(
            "descend",
            MOVE + SENSE + "result = move(candidate['position'], candidate['quaternion_wxyz'])",
            [{"kind": "trajectory_complete"}],
            300,
        )
        submit("grasp", "step([0,0,0,0,0,0,0,1], repeat=25)", [{"kind": "grasped"}], 25)
        submit(
            "lift",
            MOVE
            + "\npose=observe()['observation']['eef']\npose[2]+=.18\nresult=move(pose, grip=1)",
            [{"kind": "task_success"}],
            300,
            pre=[{"kind": "grasped"}],
        )
        task = command(args.run, {"command": "check"})
        report = {
            "run": str(runtime.records.root),
            "robot_task": task["status"],
            "actions": runtime.actions,
            "programs": runtime.programs,
            "checkpoint": checkpoint,
            "policy": "scripted RGB-D/IK/path integration",
        }
        runtime.records.artifact("planning-probe.json", report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if task["status"] == "PASS" else 1
    except Exception as error:
        print(
            json.dumps(
                {
                    "error": str(error),
                    "run": str(runtime.records.root),
                    "actions": runtime.actions,
                    "programs": runtime.programs,
                    "completed_stages": len(results),
                },
                ensure_ascii=False,
            )
        )
        return 1
    finally:
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    sys.exit(main())
