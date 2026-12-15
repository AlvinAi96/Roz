"""Profile-aware RGB-D reference policy for Lift/Stack on joint-control arms.

No model calls. Targets use visible red/green surfaces and declared box/gripper
priors. Kinematics, collision checks and task verdicts use privileged simulation.
"""

import argparse
import json
from pathlib import Path

from roz.envs.registry import PROFILES
from roz.runtime.client import command

MOVE = """
def move(position, quaternion=None, grip=-1):
    solution=solve_ik(position,quaternion)
    if solution['status']!='PASS':
        raise RuntimeError('IK: '+str(solution))
    path=plan_joint_path(solution['joints'])
    if path['status']!='PASS':
        raise RuntimeError('path: '+str(path))
    feedback=execute_joint_path(path['plan_id'],gripper=grip,max_steps=250)
    if feedback['status']!='PASS':
        raise RuntimeError('tracking: '+str(feedback))
    return feedback
"""
SENSE = """
failures=[]
for camera in ('robot0_eye_in_hand','agentview'):
    view=capture(camera)
    proposals=propose_grasps(view['capture_id'],'red')
    if proposals['status']=='PASS' and proposals['candidates']:
        break
    failures.append({'camera':camera,'result':proposals})
else:
    raise RuntimeError('no valid red observation: '+str(failures))
orientation=observe()['observation']['eef_quaternion_wxyz']
def move_candidate(key):
    ordered=sorted(proposals['candidates'],key=lambda c:1-abs(sum(a*b for a,b in zip(orientation,c['quaternion_wxyz']))))
    attempts=[]
    for candidate in ordered:
        solution=solve_ik(candidate[key],candidate['quaternion_wxyz'])
        if solution['status']!='PASS':
            attempts.append({'candidate':candidate,'ik':solution})
            continue
        path=plan_joint_path(solution['joints'])
        if path['status']!='PASS':
            attempts.append({'candidate':candidate,'path':path})
            continue
        # No candidate fallback after actuation starts: tracking errors need a
        # fresh observation/recovery decision, not stale proposal reuse.
        feedback=execute_joint_path(path['plan_id'],gripper=-1,max_steps=250)
        if feedback['status']!='PASS':
            raise RuntimeError('candidate tracking: '+str(feedback))
        return {'candidate':candidate,'rejected_before_motion':attempts,'feedback':feedback}
    raise RuntimeError('all current candidates rejected before motion: '+str(attempts))
"""


def run(root):
    meta = json.loads((Path(root) / "run.json").read_text())
    profile = PROFILES.get(meta["backend"])
    if profile is None or profile.controller != "JOINT_POSITION":
        raise ValueError("policy requires a registered joint-control manipulation profile")
    stack = profile.task == "Stack"
    stages = [
        ("open", "open gripper"),
        ("approach", "RGB-D red approach"),
        ("descend", "RGB-D red grasp pose"),
        ("grasp", "confirm red grasp"),
        ("lift", "lift red object"),
    ]
    if stack:
        stages += [
            ("transfer", "measure green support and transfer above it"),
            ("place", "lower with positive release clearance"),
            ("release", "release and settle"),
            ("retreat", "retreat and check native stack success"),
        ]
    command(
        root, {"command": "plan", "stages": [{"id": sid, "goal": goal} for sid, goal in stages]}
    )

    def submit(sid, code, post, estimated, pre=None):
        result = command(
            root,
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
        print(
            json.dumps(
                {
                    "stage": sid,
                    "program": result["program"]["status"],
                    "subtask": result["subtask"]["status"],
                    "budget": result.get("budget"),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
            raise RuntimeError(sid + " failed; inspect source and evidence")

    observation = command(root, {"command": "observe"})["observation"]
    zero = [0.0] * (observation["action_dim"] - 1)
    red = "cubeA" if stack else "cube"
    grasped = [{"kind": "grasped", "object": red}]
    submit(
        "open",
        f"step({zero + [-1.0]},repeat=15)",
        [{"kind": "eef_at", "position": observation["eef"], "tolerance": 0.03}],
        15,
    )
    submit(
        "approach",
        SENSE + "result=move_candidate('approach_position')",
        [{"kind": "trajectory_complete"}],
        250,
    )
    submit(
        "descend",
        SENSE + "result=move_candidate('position')",
        [{"kind": "trajectory_complete"}],
        250,
    )
    submit("grasp", f"step({zero + [1.0]},repeat=25)", grasped, 25)
    submit(
        "lift",
        MOVE + "\npose=observe()['observation']['eef']\npose[2]+=.18\nresult=move(pose,grip=1)",
        [{"kind": "object_lifted", "object": red, "margin": 0.12}]
        if stack
        else [{"kind": "task_success"}],
        250,
        grasped,
    )
    if stack:
        # Closed-gripper transfer above the visible green top. The explicit .04m
        # red-box height prior and PandaGripper insertion prior imply .045m eef
        # clearance above that top, including positive free-fall release gap.
        support = """
failures=[]
for camera in ('robot0_eye_in_hand','agentview'):
    view=capture(camera)
    support=propose_grasps(view['capture_id'],'green')
    if support['status']=='PASS' and support['candidates']:
        break
    failures.append({'camera':camera,'result':support})
else:
    raise RuntimeError('no valid green upper surface: '+str(failures))
# Reuse the measured upper-surface median, rather than the all-surface median
# biased toward the side facing an oblique camera. No green grasp is executed.
p=support['candidates'][0]['position'][:]
p[2]+=support['priors']['assumed_top_insertion_m']
"""
        submit(
            "transfer",
            MOVE + support + "\np[2]+=.17\nresult=move(p,grip=1)",
            [{"kind": "trajectory_complete"}],
            250,
            grasped,
        )
        submit(
            "place",
            MOVE + support + "\np[2]+=.045\nresult=move(p,grip=1)",
            [{"kind": "trajectory_complete"}],
            250,
            grasped,
        )
        submit(
            "release",
            f"step({zero + [-1.0]},repeat=35)",
            [{"kind": "objects_in_contact", "object": "cubeA", "other": "cubeB"}],
            35,
        )
        submit(
            "retreat",
            MOVE + "\np=observe()['observation']['eef']\np[2]+=.12\nresult=move(p)",
            [{"kind": "task_success"}],
            200,
        )
    return command(root, {"command": "check"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case-json")
    args = parser.parse_args()
    if args.case_json:
        case = json.loads(Path(args.case_json).read_text())
        if case["backend"] != json.loads((Path(args.run) / "run.json").read_text())["backend"]:
            raise ValueError("case/backend mismatch")
    result = run(args.run)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
