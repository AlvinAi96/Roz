"""Frozen RGB-D reference adapter. No LLM; native planning/checks are privileged."""

import argparse
import json

from roz.runtime.client import command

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
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case-json", required=True)
    args = parser.parse_args()
    case = json.load(open(args.case_json))
    if case["backend"] != "robosuite-lift-joint":
        raise ValueError("requires joint Panda Lift backend")
    stages = [
        ("open", "open gripper"),
        ("approach", "RGB-D approach"),
        ("descend", "RGB-D grasp pose"),
        ("grasp", "verify two finger grasp"),
        ("lift", "lift attached payload"),
    ]
    command(
        args.run, {"command": "plan", "stages": [{"id": sid, "goal": goal} for sid, goal in stages]}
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
        print(json.dumps(result), flush=True)
        if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
            raise RuntimeError(sid + " failed; no evaluation retry")

    initial = command(args.run, {"command": "observe"})["observation"]["eef"]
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
    submit(
        "descend",
        MOVE + SENSE + "result = move(candidate['position'], candidate['quaternion_wxyz'])",
        [{"kind": "trajectory_complete"}],
        300,
    )
    submit("grasp", "step([0,0,0,0,0,0,0,1], repeat=25)", [{"kind": "grasped"}], 25)
    submit(
        "lift",
        MOVE + "\npose=observe()['observation']['eef']\npose[2]+=.18\nresult=move(pose, grip=1)",
        [{"kind": "task_success"}],
        300,
        pre=[{"kind": "grasped"}],
    )


if __name__ == "__main__":
    main()
