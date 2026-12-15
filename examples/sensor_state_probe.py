"""Scripted native visual-estimator module acceptance, NOT an agent benchmark.

The red-cube fixture and generic top-pinch method are declared test assumptions.
Control uses legal camera/FK inputs. Independent native checks occur only after
irreversible sealing, never as control feedback or a product-policy input.
"""

import json
import math
import time
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.runtime.session import Runtime


def run(root, held, drop=False):
    b = create_backend("robosuite-lift", 4, 600)
    try:
        r = Runtime(root, b, Limits(600, 4, 240, 30))
        native_check = b.check

        def sealed_check(predicate):
            if not r.sealed:
                raise AssertionError("native grading reached during sensor control")
            return native_check(predicate)

        b.check = sealed_check
        r.records.artifact(
            "private/provenance.json",
            {"seed": 4, "backend": "robosuite-lift", "source_group": "native-module-visual"},
        )
        r.step([0, 0, 0, 0, 0, 0, -1], repeat=15)

        def measure():
            c = r.tool("capture", {"camera": "agentview"})
            m = r.tool("measure_color", {"capture_id": c["capture_id"], "color": "red"})
            if m["status"] != "PASS":
                raise RuntimeError("visible measurement unavailable: " + m["reason"])
            return m

        def servo(target, grip):
            for _ in range(180):
                o = r.observe()["observation"]
                err = [a - b for a, b in zip(target, o["eef"])]
                if math.sqrt(sum(x * x for x in err)) < 0.005:
                    return
                spec = o["control_spec"]
                action = []
                for i, x in enumerate(err):
                    lo, hi = spec["output_min"][i], spec["output_max"][i]
                    raw = spec["input_min"][i] + (x - lo) / (hi - lo) * (
                        spec["input_max"][i] - spec["input_min"][i]
                    )
                    action.append(max(spec["input_min"][i], min(spec["input_max"][i], raw)))
                r.step(action + [0, 0, 0, grip])
            raise RuntimeError("sensor feedback target not reached")

        first = measure()
        c = r.sensing.captures[first["capture_id"]]
        proposal = r.tool("propose_grasps", {"capture_id": first["capture_id"], "color": "red"})
        if proposal["status"] != "PASS":
            raise RuntimeError("no current candidate")
        candidate = proposal["candidates"][0]
        servo(candidate["approach_position"], -1)
        if held:
            servo(candidate["position"], -1)
        r.step([0, 0, 0, 0, 0, 0, 1], repeat=25)
        before = measure()
        start = r.observe()["observation"]["eef"]
        servo([start[0], start[1], start[2] + 0.08], 1)
        after = measure()
        predicate = {
            "kind": "visual_grasp_estimate",
            "from_event": before["evidence_event"],
            "to_event": after["evidence_event"],
            "min_translation": 0.03,
            "relative_tolerance": 0.03,
        }
        estimate = r.check(predicate)
        drop_estimate = None
        if drop:
            r.step([0, 0, 0, 0, 0, 0, -1], repeat=20)
            current = r.observe()["observation"]["eef"]
            servo([current[0], current[1], current[2] + 0.06], -1)
            dropped = measure()
            drop_estimate = r.check(
                {
                    "kind": "visual_drop_estimate",
                    "grasp_from_event": before["evidence_event"],
                    "grasp_to_event": after["evidence_event"],
                    "current_event": dropped["evidence_event"],
                    "relative_tolerance": 0.03,
                }
            )
        # Independent validation only after irreversible sealing; no return path to control.
        r.seal_grade()
        truth = b.check({"kind": "grasped"}).json()
        result = {
            "expected_held": held,
            "released": drop,
            "drop_estimate": drop_estimate,
            "estimate": estimate,
            "evaluator_only_native_grasp": truth,
            "actions": r.actions,
            "scope": "scripted module integration using legal camera/FK control; not a Coding Agent performance case",
        }
        r.records.artifact("private/visual-module-validation.json", result)
        r.finish()
        print(
            json.dumps(
                {
                    "expected_held": held,
                    "released": drop,
                    "estimate": estimate,
                    "drop_estimate": drop_estimate,
                    "truth_status": truth["status"],
                    "actions": r.actions,
                }
            ),
            flush=True,
        )
        return result
    finally:
        b.close()


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]), sys.argv[2] in ("held", "drop"), drop=sys.argv[2] == "drop")
