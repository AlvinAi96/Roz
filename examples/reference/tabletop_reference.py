"""Trusted synthetic fixture policy. No model and no physical benchmark."""

import argparse
import json

from roz.runtime.client import command


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case-json", required=True)
    args = parser.parse_args()
    case = json.load(open(args.case_json))
    if case["backend"] != "tabletop":
        raise ValueError("tabletop fixture only")
    command(
        args.run, {"command": "plan", "stages": [{"id": "lift", "goal": "lift synthetic cube"}]}
    )
    result = command(
        args.run,
        {
            "command": "execute",
            "segment": {
                "id": "lift",
                "code": """cube=observe()['observation']['cube']
for target,grip in [(cube,-1),([cube[0],cube[1],.22],1)]:
    for _ in range(30):
        pos=observe()['observation']['eef']
        delta=[a-b for a,b in zip(target,pos)]
        if sum(d*d for d in delta)<1e-8:
            step([0,0,0,grip])
            break
        step([max(-.03,min(.03,d)) for d in delta]+[grip])
    else:
        raise RuntimeError('servo deadline')
result=True
""",
                "preconditions": [],
                "postconditions": [{"kind": "task_success"}],
                "estimated_actions": 65,
                "timeout_s": 10,
            },
        },
    )
    print(json.dumps(result))
    if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
        raise RuntimeError("fixture lift failed")


if __name__ == "__main__":
    main()
