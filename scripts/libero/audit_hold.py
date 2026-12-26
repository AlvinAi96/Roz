"""Evaluator-only diagnostics on sealed LIBERO action logs, never a new attempt.

Use the frozen runtime on PYTHONPATH. No agent, code execution from logs, changes
to trial directories, or scoring feedback. Unreproducible rows remain UNKNOWN.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path


def distance(a, b):
    if len(a) != len(b) or not all(math.isfinite(x) for x in [*a, *b]):
        raise ValueError("incompatible state")
    return max(abs(x - y) for x, y in zip(a, b))


def check(case_dir, row, horizon):
    from roz.envs import create_backend

    case = row["case"]
    terminal = row["report"]["task"]["evidence"]["observation"]
    backend = create_backend(case["backend"], case["seed"], horizon)
    try:
        env = backend.env
        initial = backend.observe()
        for key in ("bddl_sha256", "init_file_sha256", "selected_state_sha256"):
            if initial["benchmark"][key] != terminal["benchmark"][key]:
                raise ValueError("initial provenance mismatch")
        if env.control_freq != 20 or initial["steps"] != 0 or env._check_success():
            raise ValueError("unexpected initial conditions")
        # No camera feedback is used in this open-loop diagnostic. Check the
        # actual robot state after every recorded action block before extending.
        for name in list(env.observation_names):
            if name.endswith(("_image", "_depth")):
                env.modify_observable(name, "enabled", False)
        obs = initial
        error = 0.0
        count = 0
        with (case_dir / "run/events.jsonl").open() as events:
            for line in events:
                event = json.loads(line)
                if event["kind"] != "action":
                    continue
                for _ in range(event["actual_steps"]):
                    obs = backend.step(event["action"])
                expected = event["observation"]
                count += 1
                if obs["steps"] != expected["steps"]:
                    raise ValueError("step mismatch")
                for k in ("eef", "joints", "gripper_qpos", "eef_quaternion_wxyz"):
                    error = max(error, distance(obs[k], expected[k]))
                if error > 1e-8:
                    raise ValueError("robot divergence at event " + str(event["id"]))
        if obs["steps"] != terminal["steps"] or obs["steps"] != row["report"]["actions_confirmed"]:
            raise ValueError("terminal count mismatch")
        for name, obj in terminal["objects"].items():
            for k in ("position", "quaternion_wxyz"):
                error = max(error, distance(obs["objects"][name][k], obj[k]))
        if error > 1e-8:
            raise ValueError("terminal object divergence")
        if ("PASS" if env._check_success() else "FAIL") != row["task_status"]:
            raise ValueError("terminal predicate mismatch")
        if obs["steps"] + 40 > horizon:
            raise ValueError("insufficient simulation horizon")
        robot = env.robots[0]
        gripper = {env.sim.model.geom_name2id(g) for g in robot.gripper.contact_geoms}
        if not gripper or min(gripper) < 0:
            raise ValueError("missing gripper geometry")

        def external_contact():
            return any(
                (c.geom1 in gripper) != (c.geom2 in gripper)
                for c in env.sim.data.contact[: env.sim.data.ncon]
            )

        start = float(env.sim.data.time)
        contacts = []
        failures = []
        widths = []
        for i in range(41):
            if i:
                obs = backend.step([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0])
            if external_contact():
                contacts.append(i)
            if not env._check_success():
                failures.append(i)
            widths.append(abs(obs["gripper_qpos"][0] - obs["gripper_qpos"][1]))
        elapsed = float(env.sim.data.time) - start
        if abs(elapsed - 2.0) > 1e-7:
            raise ValueError("unexpected elapsed simulation time")
        return dict(
            reproduction="PASS",
            blocks=count,
            steps=terminal["steps"],
            max_abs_error=error,
            terminal_opening_m=widths[0],
            min_opening_m=min(widths),
            contact_samples=contacts,
            predicate_false_samples=failures,
            extension_sim_seconds=elapsed,
            contact_free_native_hold=not failures and not contacts,
        )
    finally:
        backend.close()


def main():
    from roz.eval.evidence import verify_results
    from roz.eval.plan import verify_plan

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    root = args.plan.resolve().parent
    if args.out.resolve().is_relative_to(root) or args.out.exists():
        p.error("choose a new path outside the study")
    plan = verify_plan(args.plan)
    _, rows = verify_results(args.plan)
    sealed = [r for r in rows if r["execution_status"] != "not_run"]
    if not sealed or any(not r["case"]["backend"].startswith("libero-") for r in sealed):
        p.error("requires sealed LIBERO results")
    results = []
    for row in sealed:
        case = row["case"]
        d = root / "cases" / case["id"]
        try:
            report = check(d, row, plan["limits"]["actions"])
        except (ValueError, TypeError, KeyError) as exc:
            report = dict(reproduction="UNKNOWN", reason=str(exc), contact_free_native_hold=None)
        results.append(
            dict(
                id=case["id"],
                native=row["task_status"],
                eligible=row["eligible"],
                seal_sha256=hashlib.sha256((d / "seal.json").read_bytes()).hexdigest(),
                **report,
            )
        )
        print(
            case["id"],
            report.get("reason", report["reproduction"]),
            report["contact_free_native_hold"],
            flush=True,
        )
    record = dict(
        plan_id=plan["plan_id"],
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="posthoc diagnostic only, never assigned to an agent or included in benchmark grades",
        protocol="Recorded controls, camera updates disabled, robot block endpoints and final object poses within 1e-8, matching terminal predicate. Then 40 zero OSC delta/open steps. Check native predicate and external gripper contact at t=0 and every 0.05 simulated seconds. No claim between samples or beyond two seconds.",
        cases=results,
    )
    with args.out.open("x") as out:
        json.dump(record, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
