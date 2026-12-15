"""汇总动作账单、模型回执与遥测。缺失费用保持未知。"""

import copy
import json
import math
import re
from pathlib import Path

from roz.records.database import terminal_status
from roz.records.store import digest, read_events

SENSITIVE = {
    "authorization",
    "api_key",
    "x-api-key",
    "access_token",
    "refresh_token",
    "client_secret",
    "password",
    "secret",
    "cookie",
    "set-cookie",
}


def redact(value):
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if str(key).casefold() in SENSITIVE else redact(child))
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [redact(child) for child in value]
    return value


class Accounting:
    def __init__(self, runtime):
        self.runtime = runtime
        self.calls = {}
        self.warned = False

    def record(
        self,
        call_id,
        provider,
        model,
        request,
        response=None,
        error=None,
        usage=None,
        cost_usd=None,
        elapsed_s=None,
    ):
        if not isinstance(call_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", call_id):
            raise ValueError("call_id must be a stable 1..128 character identifier")
        if any(not isinstance(v, str) or not v.strip() or len(v) > 200 for v in (provider, model)):
            raise ValueError("provider and model are required short text")
        if response is None and error is None:
            raise ValueError("record a terminal response or error, not an uncompleted call")
        if error is not None and not isinstance(error, str):
            raise ValueError("error must be text or null")
        usage = usage or {}
        if not isinstance(usage, dict) or set(usage) - {
            "input_tokens",
            "output_tokens",
            "cached_input_tokens",
        }:
            raise ValueError("unsupported usage fields")
        usage = {
            key: usage.get(key) for key in ("input_tokens", "output_tokens", "cached_input_tokens")
        }
        for value in usage.values():
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError("token counts must be nonnegative integers or null")
        if (
            usage["cached_input_tokens"] is not None
            and usage["input_tokens"] is not None
            and usage["cached_input_tokens"] > usage["input_tokens"]
        ):
            raise ValueError("cached input tokens cannot exceed total input tokens")
        for value in (cost_usd, elapsed_s):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError("cost and duration must be finite nonnegative numbers or null")
        payload = {
            "call_id": call_id,
            "provider": provider,
            "model": model,
            "request": redact(request),
            "response": redact(response),
            "error": error,
            "usage": usage,
            "cost_usd": cost_usd,
            "elapsed_s": elapsed_s,
            "status": "FAIL" if error is not None else "PASS",
            "provenance": "externally reported; not provider-attested; hidden reasoning not captured",
        }
        fingerprint = digest(payload)
        existing = self.calls.get(call_id)
        if existing is not None:
            if existing["payload_hash"] != fingerprint:
                raise ValueError("call_id already recorded with different terminal content")
            return copy.deepcopy(existing["receipt"])
        relative = "artifacts/model_calls/" + digest(call_id)[:24] + ".json"
        (self.runtime.records.root / "artifacts/model_calls").mkdir(exist_ok=True)
        self.runtime.records.artifact(relative, payload)
        event = self.runtime.event(
            "model_call", call=payload, artifact=relative, payload_hash=fingerprint
        )
        receipt = {
            "call_id": call_id,
            "status": payload["status"],
            "artifact": relative,
            "evidence_event": event["id"],
            "payload_hash": fingerprint,
        }
        self.calls[call_id] = {"payload_hash": fingerprint, "payload": payload, "receipt": receipt}
        # 同一回执重复到达只复用已有账目。未知费用不会被估成零。
        summary = self.summary()
        if summary["warning"] and not self.warned:
            self.warned = True
            self.runtime.event(
                "cost_warning",
                threshold_usd=summary["cost_warning_usd"],
                known_cost_usd=summary["known_cost_usd_sum"],
            )
        receipt["cost_warning"] = summary["warning"]
        self.runtime.persist()
        return copy.deepcopy(receipt)

    def summary(self):
        return model_summary(
            [value["payload"] for value in self.calls.values()],
            self.runtime.meta.get("model_usage_coverage", "unavailable"),
            self.runtime.limits.cost_warning_usd,
        )


def model_summary(calls, coverage="unavailable", cost_warning_usd=None):
    result = {
        "reported_calls": len(calls),
        "reported_failures": sum(c["status"] == "FAIL" for c in calls),
        "coverage": coverage,
        "known_cost_usd_sum": sum(c["cost_usd"] for c in calls if c["cost_usd"] is not None),
        "unknown_cost_calls": sum(c["cost_usd"] is None for c in calls),
        "provider_attested": False,
        "scope": "externally reported provider/model calls; local learned-controller inference is tracked separately",
    }
    result["cost_warning_usd"] = cost_warning_usd
    result["warning"] = (
        cost_warning_usd is not None and result["known_cost_usd_sum"] >= cost_warning_usd
    )
    result["reported_cost_complete"] = all(c["cost_usd"] is not None for c in calls)
    result["reported_cost_usd"] = (
        result["known_cost_usd_sum"]
        if result["reported_cost_complete"] and (calls or coverage == "not_used")
        else None
    )
    for field in ("input_tokens", "output_tokens", "cached_input_tokens"):
        values = [c["usage"].get(field) for c in calls]
        complete = all(v is not None for v in values) and (bool(calls) or coverage == "not_used")
        result[field] = sum(values) if complete else None
        result[field + "_known_sum"] = sum(v for v in values if v is not None)
    result["total_model_cost_usd"] = 0.0 if coverage == "not_used" and not calls else None
    return result


def vla_summary(events):
    """汇总短段推理请求、服务耗时和实际确认的动作数。"""
    replies = [e for e in events if e["kind"] == "vla_inference"]
    failures = [e for e in events if e["kind"] == "vla_inference_failed"]
    peaks = [
        e["device_peak_allocated_bytes"]
        for e in replies
        if e.get("device_peak_allocated_bytes") is not None
    ]
    started = sum(e["kind"] == "vla_inference_started" for e in events)
    return {
        "requests": started,
        "inferences": len(replies),
        "failed": len(failures),
        "pending": started - len(replies) - len(failures),
        "request_s": sum(e["elapsed_s"] for e in replies + failures),
        "peak_allocated_bytes": max(peaks, default=None),
        "confirmed_actions_in_returned_segments": sum(
            e["result"]["actual_steps"] for e in events if e["kind"] == "vla_finished"
        ),
    }


def load_run_report(root):
    root = Path(root).resolve()
    if not (root / "run.json").exists() and (root / "supervisor.json").exists():
        supervision = json.loads((root / "supervisor.json").read_text())
        return {
            "run_id": supervision["run_id"],
            "phase": supervision["phase"],
            "backend": supervision["backend"],
            "seed": supervision["seed"],
            "task": {
                "status": "NOT_CHECKED",
                "reason": "runtime initialization has no completed record",
                "evidence": {},
            },
            "terminal": supervision["status"] not in ("starting", "running"),
            "runtime_terminal": False,
            "execution_status": supervision["status"],
            "host_supervision": supervision,
            "wall_s": supervision.get("wall_s"),
            "wall_scope": "supervised host lifetime; runtime initialization incomplete",
            "actions_debited": 0,
            "actions_confirmed": 0,
            "unconfirmed_actions": 0,
            "actions_exact": 0,
            "programs": 0,
            "failed_programs": 0,
            "failed_or_unchecked_subtasks": 0,
            "restore_attempts": 0,
            "tool_calls": {},
            "model": model_summary([]),
            "vla": vla_summary([]),
            "learned_policy": {
                "inferences": 0,
                "inference_s": 0,
                "models": [],
                "local_compute_cost_usd": None,
            },
            "incomplete_event_tail": False,
        }
    meta = json.loads((root / "run.json").read_text())
    state = json.loads((root / "state.json").read_text())
    events, incomplete_tail = read_events(root / "events.jsonl")
    supervisor_path = root / "supervisor.json"
    supervision = json.loads(supervisor_path.read_text()) if supervisor_path.is_file() else None
    supervised_terminal = supervision is not None and supervision["status"] not in (
        "starting",
        "running",
    )
    finished = next((e for e in reversed(events) if e["kind"] == "run_finished"), None)
    budget = finished["budget"] if finished else state["budget"]
    progress = root / "progress.json"
    task = finished["task"] if finished else state["task"]
    if finished is None and progress.is_file():
        live = json.loads(progress.read_text())
        budget = live["budget"]
        task = live.get("task", task)
    grade = root / "private/terminal-grade.json"
    if grade.is_file():
        terminal_grade = json.loads(grade.read_text())
        if terminal_grade.get("sealed") is True:
            task = {**terminal_grade["check"], "status": terminal_status(root)}
    debited = budget["actions_used"]
    confirmed = budget.get("actions_confirmed")
    if confirmed is None:
        # Legacy successful action events acknowledge their entire batch; errored
        # batches cannot establish exactly how many backend calls took effect.
        confirmed = sum(e["actual_steps"] for e in events if e["kind"] == "action")
    if not 0 <= confirmed <= debited:
        raise ValueError("inconsistent action counters")
    calls = [e["call"] for e in events if e["kind"] == "model_call"]
    stages = [e for e in events if e["kind"] == "segment_finished"]
    tools = [e for e in events if e["kind"] == "tool_started"]
    counts = {}
    for event in tools:
        counts[event["tool"]] = counts.get(event["tool"], 0) + 1
    learned = [event for event in events if event["kind"] == "learned_policy_inference"]
    return {
        "run_id": meta["run_id"],
        "phase": meta["phase"],
        "backend": meta["backend"],
        "seed": meta.get("seed"),
        "task": task,
        "terminal": finished is not None or supervised_terminal,
        "runtime_terminal": finished is not None,
        "host_supervision": supervision,
        "incomplete_event_tail": incomplete_tail,
        "wall_s": supervision["wall_s"]
        if supervised_terminal
        else finished["wall_s"]
        if finished
        else max(0.0, meta["limits"]["seconds"] - budget["seconds_remaining"]),
        "wall_scope": "supervised host lifetime including initialization and idle waits"
        if supervised_terminal
        else "complete runtime lifetime"
        if finished
        else "recorded lower bound; run has no terminal event",
        "actions_debited": debited,
        "actions_confirmed": confirmed,
        "unconfirmed_actions": debited - confirmed,
        "actions_exact": confirmed if confirmed == debited else None,
        "programs": budget["programs_used"],
        "failed_programs": sum(e["program"]["status"] != "PASS" for e in stages),
        "failed_or_unchecked_subtasks": sum(e["subtask"]["status"] != "PASS" for e in stages),
        "restore_attempts": sum(e["kind"] in ("restored", "restore_failed") for e in events),
        "tool_calls": counts,
        "vla": vla_summary(events),
        "model": model_summary(
            calls,
            meta.get("model_usage_coverage", "unavailable"),
            meta.get("limits", {}).get("cost_warning_usd"),
        ),
        "learned_policy": {
            "inferences": len(learned),
            "rejected_inferences": sum(not event["valid"] for event in learned),
            "inference_s": sum(event["duration_s"] for event in learned),
            "local_compute_cost_usd": None,
            "models": meta.get("learned_policies", []),
            "scope": "local controller inference; compute time included in run wall time; external generative model calls are separate",
        },
        "execution_status": supervision["status"]
        if supervised_terminal
        else finished.get("execution_status")
        if finished
        else None,
    }
