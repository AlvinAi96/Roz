"""本机外部动作策略的请求和注册接口。模型权重通过独立配置提供。"""

import base64
import json
import math
import re
import time
import urllib.request
from urllib.parse import urlsplit

from roz.contracts import finite_vector
from roz.records.store import digest
from roz.runtime.access import AccessPolicy

ROLE = "instruction forwarded to declared external provider; language grounding is not locally certified"


def validate(model, binding):
    required = {
        "schema",
        "kind",
        "id",
        "backends",
        "controller",
        "action_dim",
        "action_bounds",
        "error_bounds_m",
        "instruction_role",
        "training",
        "content_sha256",
        "endpoint",
        "timeout_s",
        "max_chunk",
        "observation_profile",
        "declared_model",
        "model_sha256",
        "task_prior",
        "privileged_inputs",
        "camera",
    }
    if (
        set(model) != required
        or type(model.get("schema")) is not int
        or model.get("schema") != 1
        or model.get("kind") != "http_action_policy"
    ):
        raise ValueError("invalid remote action-policy manifest fields")
    if model["content_sha256"] != digest({k: v for k, v in model.items() if k != "content_sha256"}):
        raise ValueError("remote policy checksum mismatch")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(model["id"])):
        raise ValueError("invalid policy id")
    dimension, controller, bounds = binding(model["backends"])
    if (
        model["action_dim"] != dimension
        or model["controller"] != controller
        or model["action_bounds"] != bounds
    ):
        raise ValueError("remote action contract disagrees with declared backend")
    url = urlsplit(model["endpoint"])
    if (
        url.scheme != "http"
        or url.hostname not in ("127.0.0.1", "::1")
        or not url.port
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "remote model endpoint must be an explicit credential-free literal loopback HTTP URL"
        )
    if (
        not isinstance(model["timeout_s"], (int, float))
        or isinstance(model["timeout_s"], bool)
        or not math.isfinite(model["timeout_s"])
        or not 0 < model["timeout_s"] <= 30
    ):
        raise ValueError("provider timeout must be in (0,30] seconds")
    if type(model["max_chunk"]) is not int or not 1 <= model["max_chunk"] <= 32:
        raise ValueError("max_chunk must be 1..32")
    if model["observation_profile"] not in ("proprio", "rgb", "rgbd"):
        raise ValueError("invalid provider observation profile")
    if model["camera"] not in ("agentview", "robot0_eye_in_hand"):
        raise ValueError("invalid provider camera")
    if type(model["task_prior"]) is not bool or type(model["privileged_inputs"]) is not bool:
        raise ValueError("provider prior and privilege declarations must be explicit booleans")
    if not isinstance(model["declared_model"], str) or not 1 <= len(model["declared_model"]) <= 200:
        raise ValueError("declared provider model id required")
    if not re.fullmatch(r"[0-9a-f]{64}", str(model["model_sha256"])):
        raise ValueError("declared model artifact SHA-256 required")
    training = model["training"]
    if (
        not isinstance(training, dict)
        or set(training) != {"method", "source", "scope", "wall_s"}
        or training["method"] != "external_provider"
        or training["wall_s"] is not None
    ):
        raise ValueError(
            "external training provenance must be declared; unknown training cost remains null"
        )
    if any(
        not isinstance(training[k], str) or not 1 <= len(training[k]) <= 2000
        for k in ("source", "scope")
    ):
        raise ValueError("external training source and evidence scope required")
    if model["instruction_role"] != ROLE or model["error_bounds_m"] is not None:
        raise ValueError("remote instruction/domain contract must be explicit")
    return model


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def response(value, model, remaining):
    if not isinstance(value, dict) or set(value) - {
        "actions",
        "done",
        "model",
        "model_sha256",
        "usage",
    }:
        raise ValueError("provider returned unexpected fields")
    if (
        value.get("model") != model["declared_model"]
        or value.get("model_sha256") != model["model_sha256"]
    ):
        raise ValueError("provider model version mismatch")
    if type(value.get("done")) is not bool:
        raise ValueError("provider done must be boolean")
    actions = value.get("actions")
    if not isinstance(actions, list) or not 0 <= len(actions) <= min(model["max_chunk"], remaining):
        raise ValueError("provider chunk exceeds declared remaining action budget")
    if not actions and not value["done"]:
        raise ValueError("empty nonterminal provider response")
    for action in actions:
        finite_vector(action, model["action_dim"])
        if any(not lo <= x <= hi for x, lo, hi in zip(action, *model["action_bounds"])):
            raise ValueError("provider action exceeds bounds")
    usage = value.get("usage") or {}
    if not isinstance(usage, dict) or set(usage) - {
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
    }:
        raise ValueError("invalid provider usage")
    if any(type(v) is not int or v < 0 for v in usage.values()):
        raise ValueError("invalid provider token counts")
    if usage.get("cached_input_tokens", 0) > usage.get(
        "input_tokens", usage.get("cached_input_tokens", 0)
    ):
        raise ValueError("cached tokens exceed input tokens")
    return value


def run(owner, entry, instruction, goal, gripper, max_steps, tolerance):
    r = owner.runtime
    model = entry["model"]
    if not isinstance(instruction, str) or not 1 <= len(instruction) <= 4000:
        raise ValueError("bounded visible instruction required")
    if type(max_steps) is not int or not 1 <= max_steps <= 1000:
        raise ValueError("max_steps must be 1..1000")
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not math.isfinite(tolerance)
        or tolerance <= 0
    ):
        raise ValueError("positive finite stop tolerance required")
    if goal is not None:
        goal = finite_vector(goal, 3)
    gripper = finite_vector([gripper], 1)[0]
    if abs(gripper) > 1:
        raise ValueError("gripper goal must be in [-1,1]")
    if model["observation_profile"] == "rgbd" and r.access.sensors != "rgbd":
        return {
            "status": "UNKNOWN",
            "reason": "provider requires declared RGB-D; no depth fallback allowed",
        }
    predicate = (
        {"kind": "eef_at", "position": goal, "tolerance": tolerance} if goal is not None else None
    )
    started = time.monotonic()
    before = r.actions
    status = "UNKNOWN"
    reason = "policy stop without host physical postcondition"
    last_check = None
    r.guard(max_steps)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    while r.actions - before < max_steps:
        r.guard()
        owner.verify()
        if predicate is not None:
            last_check = r.check(predicate)
            if last_check["status"] == "PASS":
                status = "PASS"
                reason = "host verified end-effector goal"
                break
        remaining = max_steps - (r.actions - before)
        public = AccessPolicy(
            privileged=model["privileged_inputs"],
            task_prior=r.access.task_prior,
            sensors=r.access.sensors,
        )
        observation = public.observation(r.backend.observe(), r.meta["instruction"])
        request = {
            "schema": 1,
            "instruction": instruction,
            "observation": observation,
            "goal": goal,
            "gripper_goal": gripper,
            "remaining_actions": remaining,
            "max_chunk": min(remaining, model["max_chunk"]),
        }
        evidence_request = dict(request)
        if model["observation_profile"] != "proprio":
            capture = r.sensing.capture(model["camera"])
            if capture.get("status") != "PASS":
                return {"status": "UNKNOWN", "reason": "provider image sensor unavailable"}
            sensor = {"calibration": capture["calibration"], "depth_noise": capture["depth_noise"]}
            refs = {}
            names = ("rgb",) if model["observation_profile"] == "rgb" else ("rgb", "depth")
            for name in names:
                path = r.records.root / capture["artifacts"][name]
                sensor[name + "_base64"] = base64.b64encode(path.read_bytes()).decode()
                refs[name] = {
                    "artifact": capture["artifacts"][name],
                    "sha256": capture["sha256"][path.name],
                }
            request["sensor"] = sensor
            evidence_request["sensor"] = {
                "calibration": capture["calibration"],
                "depth_noise": capture["depth_noise"],
                "binary_artifacts": refs,
            }
        owner.inferences += 1
        identifier = "remote-" + model["id"] + "-" + str(owner.inferences)
        tick = time.monotonic()
        value = None
        error = None
        try:
            packet = urllib.request.Request(
                model["endpoint"],
                data=json.dumps(request, allow_nan=False).encode(),
                headers={"Content-Type": "application/json"},
            )
            with opener.open(
                packet, timeout=min(model["timeout_s"], r.budget()["seconds_remaining"])
            ) as stream:
                payload = stream.read(2 * 1024 * 1024 + 1)
            if len(payload) > 2 * 1024 * 1024:
                raise ValueError("provider response too large")
            value = response(json.loads(payload), model, remaining)
        except (ValueError, OSError) as failure:
            owner.rejected += 1
            error = "remote provider failed (" + type(failure).__name__ + ")"
        elapsed = time.monotonic() - tick
        owner.inference_s += elapsed
        r.accounting.record(
            identifier,
            "http-policy",
            model["declared_model"],
            evidence_request,
            response=value,
            error=error,
            usage=value.get("usage") if value else None,
            elapsed_s=elapsed,
        )
        r.event(
            "learned_policy_inference",
            policy_id=model["id"],
            model_sha256=model["model_sha256"],
            action_chunk=value["actions"] if value else None,
            valid=error is None,
            duration_s=elapsed,
            scene_revision=r.scene_revision,
            observation_source="declared provider sensor contract",
        )
        if error:
            reason = error
            break
        r.guard(len(value["actions"]))
        for action in value["actions"]:
            r.step(action)
        if predicate is not None:
            last_check = r.check(predicate)
            if last_check["status"] == "PASS":
                status = "PASS"
                reason = "host verified end-effector goal"
                break
        if value["done"]:
            break
    owner.verify()
    result = {
        "status": status,
        "reason": reason,
        "policy_id": model["id"],
        "model_sha256": model["model_sha256"],
        "actual_steps": r.actions - before,
        "duration_s": time.monotonic() - started,
        "stop_check": last_check,
        "budget": r.budget(),
        "instruction_role": ROLE,
        "scope": "provider execution; physical task outcome requires independent host postconditions",
    }
    result["evidence_event"] = r.event("learned_policy_finished", result=result)["id"]
    return result
