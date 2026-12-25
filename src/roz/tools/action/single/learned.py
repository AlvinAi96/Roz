"""读取带摘要的 JSON 权重，运行经登记的目标条件控制器。"""

import copy
import json
import math
import re
import time
from pathlib import Path

from roz.contracts import finite_vector
from roz.envs.registry import LIBERO_TASKS, PROFILES
from roz.memory.library import file_hash
from roz.records.store import atomic_json, digest

FEATURES = ["goal_minus_eef_x", "goal_minus_eef_y", "goal_minus_eef_z", "gripper_goal", "bias"]
INSTRUCTION_ROLE = (
    "visible annotation; numerical goal supplied explicitly; no language understanding"
)


def numpy():
    try:
        import numpy as np
    except ImportError as error:
        raise ValueError("learned policies require NumPy; install the learning extra") from error
    return np


def binding(backends):
    if (
        not isinstance(backends, list)
        or not backends
        or not all(isinstance(name, str) for name in backends)
        or len(set(backends)) != len(backends)
    ):
        raise ValueError("declare unique compatible backends")
    specs = []
    for name in backends:
        if name == "tabletop":
            specs.append((4, None, [[-0.03] * 3 + [-1.0], [0.03] * 3 + [1.0]]))
        elif name in LIBERO_TASKS or name in PROFILES and PROFILES[name].controller == "OSC_POSE":
            specs.append((7, "OSC_POSE", [[-1.0] * 7, [1.0] * 7]))
        else:
            raise ValueError(
                "Cartesian learned controllers support tabletop or native OSC_POSE profiles"
            )
    if any(spec != specs[0] for spec in specs):
        raise ValueError("backends must share action units, controller and dimensions")
    return specs[0]


def validate(document):
    if isinstance(document, dict) and document.get("kind") == "http_action_policy":
        from roz.tools.action.single.remote_policy import validate as validate_remote

        return validate_remote(document, binding)
    if (
        not isinstance(document, dict)
        or type(document.get("schema")) is not int
        or document.get("schema") != 1
        or document.get("kind") != "linear_cartesian_delta"
    ):
        raise ValueError("unsupported learned policy manifest")
    allowed = {
        "schema",
        "kind",
        "id",
        "backends",
        "controller",
        "action_dim",
        "action_bounds",
        "features",
        "weights",
        "max_abs_error_m",
        "error_bounds_m",
        "instruction_role",
        "training",
        "content_sha256",
    }
    if set(document) - allowed:
        raise ValueError("unsupported learned policy metadata fields")
    content = {key: value for key, value in document.items() if key != "content_sha256"}
    if document.get("content_sha256") != digest(content):
        raise ValueError("learned policy content checksum mismatch")
    if not isinstance(document.get("id"), str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}", document["id"]
    ):
        raise ValueError("policy id must be a safe name")
    dimension, controller, bounds = binding(document.get("backends"))
    if (
        document.get("action_dim") != dimension
        or document.get("controller") != controller
        or document.get("action_bounds") != bounds
    ):
        raise ValueError("manifest action contract disagrees with its backends")
    if (
        document.get("features") != FEATURES
        or not isinstance(document.get("weights"), list)
        or len(document["weights"]) != dimension
    ):
        raise ValueError("invalid learned feature or weight dimensions")
    for row in document["weights"]:
        finite_vector(row, len(FEATURES))
    domain = document.get("max_abs_error_m")
    if (
        isinstance(domain, bool)
        or not isinstance(domain, (int, float))
        or not math.isfinite(domain)
        or not 0 < domain <= 0.25
    ):
        raise ValueError("training-domain error bound must be finite in (0,.25] metres")
    error_bounds = document.get("error_bounds_m")
    if not isinstance(error_bounds, list) or len(error_bounds) != 2:
        raise ValueError("per-axis observed training bounds required")
    lower, upper = [finite_vector(row, 3) for row in error_bounds]
    if any(
        not lo < hi or abs(lo) > domain + 1e-10 or abs(hi) > domain + 1e-10
        for lo, hi in zip(lower, upper)
    ):
        raise ValueError("invalid per-axis training bounds")
    training = document.get("training", {})
    if isinstance(training, dict) and set(training) - {
        "method",
        "rank",
        "examples",
        "dataset_sha256",
        "source",
        "training_rmse",
        "wall_s",
        "scope",
    }:
        raise ValueError("unsupported training metadata fields")
    if (
        not isinstance(training, dict)
        or training.get("method") != "least_squares"
        or training.get("rank") != len(FEATURES)
    ):
        raise ValueError("full-rank training provenance required")
    if not isinstance(training.get("examples"), int) or training["examples"] < 10:
        raise ValueError("insufficient declared training examples")
    if not re.fullmatch("[0-9a-f]{64}", str(training.get("dataset_sha256", ""))):
        raise ValueError("training dataset checksum required")
    for key in ("training_rmse", "wall_s"):
        value = training.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise ValueError("training metrics must be finite nonnegative values")
    if document.get("instruction_role") != INSTRUCTION_ROLE:
        raise ValueError("instruction interpretation must be explicit")
    return document


def load(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("policy must be a plain JSON manifest of at most 2 MiB")
    return validate(json.loads(path.read_text()))


def fit(dataset, output, policy_id, backends):
    """Offline least squares. Training fit is not held-out robot evidence."""
    np = numpy()
    started = time.monotonic()
    dataset = Path(dataset)
    source = json.loads(dataset.read_text())
    if not isinstance(source, dict):
        raise ValueError("dataset must be a JSON object")
    examples = source.get("examples", [])
    if not isinstance(examples, list) or len(examples) < 10 or len(examples) > 100000:
        raise ValueError("dataset needs 10..100000 examples")
    dimension, controller, bounds = binding(backends)
    x, y = [], []
    for row in examples:
        if not isinstance(row, dict) or not {"error_xyz", "gripper", "action"} <= row.keys():
            raise ValueError("training rows require error_xyz, gripper and action")
        error = finite_vector(row["error_xyz"], 3)
        grip = finite_vector([row["gripper"]], 1)[0]
        action = finite_vector(row["action"], dimension)
        if abs(grip) > 1 or any(not lo <= a <= hi for a, lo, hi in zip(action, *bounds)):
            raise ValueError("training action/gripper exceeds the backend contract")
        x.append(error + [grip, 1.0])
        y.append(action)
    weights, _, rank, _ = np.linalg.lstsq(np.array(x), np.array(y), rcond=None)
    if int(rank) != len(FEATURES):
        raise ValueError("training features are rank deficient; cannot identify this controller")
    predicted = np.array(x) @ weights
    document = {
        "schema": 1,
        "kind": "linear_cartesian_delta",
        "id": policy_id,
        "backends": list(backends),
        "controller": controller,
        "action_dim": dimension,
        "action_bounds": bounds,
        "features": FEATURES,
        "weights": weights.T.tolist(),
        "max_abs_error_m": float(np.max(np.abs(np.array(x)[:, :3]))),
        "error_bounds_m": [
            np.min(np.array(x)[:, :3], axis=0).tolist(),
            np.max(np.array(x)[:, :3], axis=0).tolist(),
        ],
        "instruction_role": INSTRUCTION_ROLE,
        "training": {
            "method": "least_squares",
            "rank": int(rank),
            "examples": len(x),
            "dataset_sha256": file_hash(dataset),
            "source": str(source.get("source", "unspecified training source"))[:2000],
            "training_rmse": float(np.sqrt(np.mean((predicted - np.array(y)) ** 2))),
            "wall_s": time.monotonic() - started,
            "scope": "training fit only; no held-out or robot performance claim",
        },
    }
    document["content_sha256"] = digest(document)
    validate(document)
    output = Path(output)
    if output.exists():
        raise ValueError("policy artifact already exists; choose a new versioned output")
    output.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(output, document)
    return document


class LearnedPolicies:
    def __init__(self, runtime, paths=()):
        self.runtime = runtime
        self.models = {}
        self.inferences = self.rejected = 0
        self.inference_s = 0.0
        if paths:
            numpy()
        for source in paths:
            model = load(source)
            if model["kind"] == "http_action_policy" and (
                (model["task_prior"] and not runtime.access.task_prior)
                or (model["privileged_inputs"] and not runtime.access.privileged)
            ):
                raise ValueError(
                    "provider prior/privilege declaration is incompatible with run information access"
                )
            if model["id"] in self.models:
                raise ValueError("duplicate learned policy id")
            relative = "artifacts/learned_policies/" + model["id"] + ".json"
            (runtime.records.root / "artifacts/learned_policies").mkdir(exist_ok=True)
            # Canonical plain-data copy is self-contained and checked on use.
            runtime.records.artifact(relative, model)
            self.models[model["id"]] = {
                "model": copy.deepcopy(model),
                "artifact": relative,
                "sha256": file_hash(runtime.records.root / relative),
                "content_sha256": model["content_sha256"],
            }
        runtime.meta["learned_policies"] = copy.deepcopy(
            [
                {
                    "id": key,
                    "kind": value["model"]["kind"],
                    "backends": value["model"]["backends"],
                    "controller": value["model"]["controller"],
                    "action_dim": value["model"]["action_dim"],
                    "error_bounds_m": value["model"]["error_bounds_m"],
                    "domain_space": (
                        "goal minus current eef in world metres; coordinate-wise observed bounds, not coverage confidence"
                        if value["model"]["kind"] == "linear_cartesian_delta"
                        else "external provider declared sensor/instruction domain; not locally attested"
                    ),
                    "artifact": value["artifact"],
                    "sha256": value["sha256"],
                    "training": value["model"]["training"],
                    "instruction_role": value["model"]["instruction_role"],
                }
                for key, value in self.models.items()
            ]
        )

    def summary(self):
        return {
            "inferences": self.inferences,
            "rejected_inferences": self.rejected,
            "inference_s": self.inference_s,
            "models": copy.deepcopy(self.runtime.meta["learned_policies"]),
            "local_compute_cost_usd": None,
            "scope": "local controller inference; time included in run wall time; no automatic hardware billing estimate",
        }

    def verify(self):
        for entry in self.models.values():
            if file_hash(self.runtime.records.root / entry["artifact"]) != entry["sha256"]:
                raise ValueError("registered learned policy artifact changed")
            content = {
                key: value for key, value in entry["model"].items() if key != "content_sha256"
            }
            if digest(content) != entry["content_sha256"]:
                raise ValueError("registered learned policy parameters changed")

    def run(self, policy_id, instruction, goal=None, gripper=-1.0, max_steps=50, tolerance=0.006):
        r = self.runtime
        entry = self.models.get(policy_id)
        if entry is None:
            return {"status": "UNKNOWN", "reason": "learned policy is not configured on this host"}
        self.verify()
        model = entry["model"]
        obs = r.access.observation(r.backend.observe(), r.meta["instruction"])
        if (
            r.backend.name not in model["backends"]
            or obs["action_dim"] != model["action_dim"]
            or getattr(r.backend, "controller_name", None) != model["controller"]
        ):
            return {
                "status": "UNKNOWN",
                "reason": "learned policy backend/controller binding mismatch",
            }
        if model["kind"] == "http_action_policy":
            from roz.tools.action.single.remote_policy import run as run_remote

            return run_remote(self, entry, instruction, goal, gripper, max_steps, tolerance)
        if not isinstance(instruction, str) or not 1 <= len(instruction) <= 4000:
            raise ValueError("visible instruction must contain 1..4000 characters")
        goal = finite_vector(goal, 3)
        gripper = finite_vector([gripper], 1)[0]
        if abs(gripper) > 1:
            raise ValueError("gripper goal must be in [-1,1]")
        if (
            isinstance(max_steps, bool)
            or not isinstance(max_steps, int)
            or not 1 <= max_steps <= 1000
        ):
            raise ValueError("max_steps must be an integer in 1..1000")
        if (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or tolerance <= 0
        ):
            raise ValueError("positive finite goal tolerance required")
        np = numpy()
        weights = np.array(model["weights"])
        before = r.actions
        started = time.monotonic()
        inference_s = 0.0
        predicate = {"kind": "eef_at", "position": goal, "tolerance": tolerance}
        status, reason = "FAIL", "learned policy step cap reached"
        stop_check = None
        start = r.event(
            "learned_policy_started",
            policy_id=policy_id,
            instruction=instruction,
            goal=goal,
            model_sha256=entry["sha256"],
            artifact=entry["artifact"],
            max_steps=max_steps,
            sha256={Path(entry["artifact"]).name: entry["sha256"]},
            scope="goal-conditioned learned Cartesian controller, not VLA; proprioceptive/privileged observation",
        )
        evidence = [{"evidence_event": start["id"]}]
        try:
            r.guard()
            for index in range(max_steps + 1):
                r.guard()
                stop_check = r.check(predicate)
                if stop_check["status"] == "PASS":
                    status, reason = "PASS", "host verified end-effector goal"
                    break
                if stop_check["status"] in ("UNKNOWN", "NOT_CHECKED"):
                    status, reason = "UNKNOWN", "backend cannot establish policy stop condition"
                    break
                if index == max_steps:
                    break
                if index == 0:
                    r.guard(max_steps)  # reserve the entire declared cap
                observed = r.access.observation(r.backend.observe(), r.meta["instruction"])
                error = [a - b for a, b in zip(goal, observed["eef"])]
                if any(
                    value < lo - 1e-10 or value > hi + 1e-10
                    for value, lo, hi in zip(error, *model["error_bounds_m"])
                ):
                    status, reason = "UNKNOWN", "goal error outside declared training domain"
                    break
                features = error + [gripper, 1.0]
                tick = time.monotonic()
                output = weights @ np.array(features)
                elapsed = time.monotonic() - tick
                inference_s += elapsed
                low, high = np.array(model["action_bounds"])
                valid = bool(
                    np.isfinite(output).all()
                    and (output >= low - 1e-9).all()
                    and (output <= high + 1e-9).all()
                )
                inference = r.event(
                    "learned_policy_inference",
                    policy_id=policy_id,
                    model_sha256=entry["sha256"],
                    features=features,
                    action=output.tolist() if np.isfinite(output).all() else None,
                    valid=valid,
                    duration_s=elapsed,
                    observation_source=observed.get("measurement", "unspecified"),
                    scene_revision=r.scene_revision,
                )
                evidence.append({"evidence_event": inference["id"]})
                self.inferences += 1
                self.rejected += not valid
                self.inference_s += elapsed
                if not valid:
                    status, reason = "FAIL", "learned output violates finite backend action bounds"
                    break
                # Only machine-roundoff tolerance is saturated; genuine out of
                # range outputs are rejected above, never silently clipped.
                action = r.step(np.clip(output, low, high).tolist())
                evidence.append({"evidence_event": action["evidence_event"]})
            self.verify()
        except Exception as failure:
            r.event(
                "learned_policy_aborted",
                policy_id=policy_id,
                reason=str(failure),
                actual_steps=r.actions - before,
            )
            raise
        result = {
            "status": status,
            "reason": reason,
            "policy_id": policy_id,
            "model_sha256": entry["sha256"],
            "source_evidence": evidence,
            "artifact": entry["artifact"],
            "sha256": {Path(entry["artifact"]).name: entry["sha256"]},
            "actual_steps": r.actions - before,
            "duration_s": time.monotonic() - started,
            "inference_s": inference_s,
            "stop_check": stop_check,
            "budget": r.budget(),
            "instruction_role": model["instruction_role"],
        }
        result["evidence_event"] = r.event("learned_policy_finished", result=result)["id"]
        return result
