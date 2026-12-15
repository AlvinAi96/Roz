"""Privileged-state LIBERO reference, not a perception/LLM performance policy."""

import argparse
import json
from pathlib import Path

from roz.runtime.client import command

SERVO = """
def servo(target,grip,tolerance=.006):
    for _ in range(160):
        current=observe()['observation']['eef']
        error=[a-b for a,b in zip(target,current)]
        if sum(x*x for x in error)**.5<tolerance:
            return current
        step([max(-1.,min(1.,x/.05)) for x in error]+[0.,0.,0.,grip])
    raise RuntimeError('Cartesian feedback step cap reached')
"""


def run(root):
    meta = json.loads((Path(root) / "run.json").read_text())
    if meta["backend"] != "libero-tomato":
        raise ValueError("requires canonical LIBERO tomato task")
    stages = [
        ("open", "open and settle canonical initial state"),
        ("approach", "approach the named tomato object"),
        ("descend", "reach a declared cylindrical grasp prior"),
        ("grasp", "verify native tomato grasp"),
        ("lift", "lift clear of distractors"),
        ("transfer", "transfer above native basket region"),
        ("release", "release and settle into basket"),
        ("retreat", "retreat and check native BDDL goal"),
    ]
    command(
        root, {"command": "plan", "stages": [{"id": sid, "goal": goal} for sid, goal in stages]}
    )

    def submit(sid, code, post, estimate=160, pre=None):
        result = command(
            root,
            {
                "command": "execute",
                "segment": {
                    "id": sid,
                    "code": code,
                    "preconditions": pre or [],
                    "postconditions": post,
                    "estimated_actions": estimate,
                    "timeout_s": 90,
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
            raise RuntimeError(sid + " failed; inspect native evidence")

    o = command(root, {"command": "observe"})["observation"]
    submit(
        "open",
        "step([0,0,0,0,0,0,-1],repeat=15)",
        [{"kind": "eef_at", "position": o["eef"], "tolerance": 0.03}],
        15,
    )
    o = command(root, {"command": "observe"})["observation"]
    tomato = o["objects"]["tomato_sauce_1"]["position"]
    above = tomato[:]
    above[2] += 0.18
    grasp = tomato[:]
    grasp[2] += 0.035
    submit(
        "approach",
        SERVO + f"\nresult=servo({above!r},-1)",
        [{"kind": "eef_at", "position": above, "tolerance": 0.008}],
    )
    submit(
        "descend",
        SERVO + f"\nresult=servo({grasp!r},-1)",
        [{"kind": "eef_at", "position": grasp, "tolerance": 0.008}],
    )
    held = [{"kind": "grasped", "object": "tomato_sauce_1"}]
    submit("grasp", "step([0,0,0,0,0,0,1],repeat=25)", held, 25)
    lifted = grasp[:]
    lifted[2] = 0.31
    submit(
        "lift",
        SERVO + f"\nresult=servo({lifted!r},1)",
        [{"kind": "object_lifted", "object": "tomato_sauce_1", "margin": 0.12}],
        pre=held,
    )
    o = command(root, {"command": "observe"})["observation"]
    region = o["regions"]["basket_1_contain_region"]
    transfer = region["position"][:]
    transfer[2] += region["half_extents"][2] + 0.12
    submit(
        "transfer",
        SERVO + f"\nresult=servo({transfer!r},1)",
        [{"kind": "eef_at", "position": transfer, "tolerance": 0.008}],
        pre=held,
    )
    submit(
        "release",
        "step([0,0,0,0,0,0,-1],repeat=40)",
        [
            {
                "kind": "object_in_region",
                "object": "tomato_sauce_1",
                "region": "basket_1_contain_region",
            }
        ],
        40,
    )
    retreat = transfer[:]
    retreat[2] += 0.12
    submit("retreat", SERVO + f"\nresult=servo({retreat!r},-1)", [{"kind": "task_success"}])
    return command(root, {"command": "check"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case-json")
    args = parser.parse_args()
    print(json.dumps(run(args.run), ensure_ascii=False))


if __name__ == "__main__":
    main()
