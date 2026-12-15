#!/usr/bin/env python3
"""Posthoc evaluator audit of sealed cases; never operates a live policy/run."""

import argparse
import hashlib
import json
import time
from pathlib import Path


def audit(plan_path, case_ids, output):
    from roz.envs import create_backend
    from roz.eval.evidence import verify_results
    from roz.eval.plan import verify_plan

    if output.exists():
        raise ValueError("refusing to overwrite an audit")
    plan = verify_plan(plan_path)
    _, results = verify_results(plan_path)
    selected = [r for r in results if r["case"]["id"] in case_ids]
    if len(selected) != len(set(case_ids)) or any(
        r["execution_status"] == "not_run" for r in selected
    ):
        raise ValueError("only already sealed cases may be audited")
    rows = []
    for r in selected:
        case = r["case"]
        backend = create_backend(case["backend"], case["seed"], plan["limits"]["actions"])
        try:
            observation = backend.observe()
            steps = observation["steps"]
            if steps != 0:
                raise ValueError("initialization has charged native timesteps")
            canonical = r["report"]["task"]["evidence"]["observation"]["benchmark"]
            reset = observation["benchmark"]
            for key in ("bddl_sha256", "init_file_sha256", "selected_state_sha256"):
                if canonical[key] != reset[key]:
                    raise ValueError("canonical initial provenance differs")
            rows.append(
                {
                    "case": case,
                    "initial_native_status": backend.check({"kind": "task_success"}).json()[
                        "status"
                    ],
                    "actions": 0,
                    "native_timestep": steps,
                    "selected_state_sha256": reset["selected_state_sha256"],
                }
            )
        finally:
            backend.close()
    result = {
        "plan_id": plan["plan_id"],
        "checked_at": time.time(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_fingerprint_verified": True,
        "scope": "independent posthoc evaluator-only reset instances; no policy, controls, live-run mutation or feedback to agents",
        "cases": rows,
        "all_initial_goals_unsatisfied": all(x["initial_native_status"] == "FAIL" for x in rows),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    return {
        "cases": len(rows),
        "all_initial_goals_unsatisfied": result["all_initial_goals_unsatisfied"],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--case", action="append", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(audit(a.plan, a.case, a.out)))
