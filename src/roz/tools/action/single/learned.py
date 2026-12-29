"""登记本机 HTTP 动作策略，核对权限、动作规格和运行期间的配置摘要。"""

import copy
import json
from pathlib import Path

from roz.envs.registry import controller_for
from roz.memory.library import file_hash
from roz.records.store import digest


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
        elif controller_for(name) == "OSC_POSE":
            specs.append((7, "OSC_POSE", [[-1.0] * 7, [1.0] * 7]))
        else:
            raise ValueError(
                "external action policies support tabletop or native OSC_POSE profiles"
            )
    if any(spec != specs[0] for spec in specs):
        raise ValueError("backends must share action units, controller and dimensions")
    return specs[0]


def validate(document):
    if not isinstance(document, dict) or document.get("kind") != "http_action_policy":
        raise ValueError("only http_action_policy manifests are supported")
    from roz.tools.action.single.remote_policy import validate as validate_remote

    return validate_remote(document, binding)


def load(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("policy must be a plain JSON manifest of at most 2 MiB")
    return validate(json.loads(path.read_text()))


class LearnedPolicies:
    def __init__(self, runtime, paths=()):
        self.runtime = runtime
        self.models = {}
        self.inferences = self.rejected = 0
        self.inference_s = 0.0
        for source in paths:
            model = load(source)
            if (model["task_prior"] and not runtime.access.task_prior) or (
                model["privileged_inputs"] and not runtime.access.privileged
            ):
                raise ValueError(
                    "provider prior/privilege declaration is incompatible with run information access"
                )
            if model["id"] in self.models:
                raise ValueError("duplicate learned policy id")
            relative = "artifacts/learned_policies/" + model["id"] + ".json"
            (runtime.records.root / "artifacts/learned_policies").mkdir(exist_ok=True)
            # 冻结服务配置，运行时继续核对服务返回的模型版本。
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
                    "domain_space": "external provider declared sensor/instruction domain; not locally attested",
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
        from roz.tools.action.single.remote_policy import run as run_remote

        return run_remote(self, entry, instruction, goal, gripper, max_steps, tolerance)
