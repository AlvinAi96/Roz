"""在线编程策略。模型只能通过受控的 robot 工具观察和操作仿真。"""

import argparse
import base64
import hashlib
import json
import os
import time
from contextlib import nullcontext
from pathlib import Path

from roz.agent.provider import ProductClient
from roz.benchmarks.libero.queries import PLAN_TOOLS, sensor_packet, result_for_model
from roz.benchmarks.libero.adapter import interface
from roz.runtime.checkpoint.record import recording
from roz.runtime.policy import Policy, mode, reply
from roz.records.redaction import redact
from roz.records.store import atomic_json, dumps
from roz.runtime.access import public_artifact
from roz.runtime.client import MAX_REQUEST, SessionError, command
from roz.checks.common.budget import DEADLINE, TOO_LONG, guard_deadline
from roz.checks.schema import Paused


class Bridge:
    """把单项操作送到仿真进程。只把获准的图像与公开字段交给策略。"""

    def __init__(self, root):
        self.first = True
        self.save = None
        self.root = Path(root).resolve()
        meta = json.loads((self.root / "run.json").read_text())
        self.access = meta.get("information_access", {})
        self.snapshots = meta.get("failure_checkpoints", False)
        # 只有无相机的桌面示例支持纯状态反馈。正式评测需收到图像。
        self.requires_image = meta.get("backend") != "tabletop"
        if self.access.get("trusted_code"):
            raise ValueError(
                "product model evaluation does not permit trusted-code filesystem access"
            )

    def image(self, relative):
        path = (self.root / relative).resolve()
        if (
            self.root not in path.parents
            or not public_artifact(relative, self.access)
            or not path.is_file()
        ):
            raise ValueError("image is not a public observation artifact")
        if not public_artifact(path.relative_to(self.root).as_posix(), self.access):
            raise ValueError("image resolves to private artifact")
        if path.suffix != ".png" or path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("expected bounded PNG observation")
        data = path.read_bytes()
        return {
            "type": "inputImage",
            "imageUrl": "data:image/png;base64," + base64.b64encode(data).decode(),
        }

    def before(self, op, request, operation, position, selected):
        self.first = position == 1
        if self.save:
            self.save(op, request, operation, position, selected)

    def __call__(self, name, item):
        arguments = dict(item["arguments"])
        first, self.first = self.first, False
        include = False
        if name in PLAN_TOOLS:
            include = arguments.pop("include_waypoints", False)
            if not self.access.get("privileged"):
                arguments["check_collisions"] = False
        try:
            guard_deadline()
            result = command(
                self.root,
                {
                    "command": "operation",
                    "name": name,
                    "arguments": arguments,
                    "start_program": first and item["program"],
                },
            )
            if not isinstance(result, dict):
                result = {"value": result}
            visible = result_for_model(name, result, include_waypoints=include)
            packet = result if name == "observe" else result.get("after")
            relative = None
            if packet is not None:
                relative = packet.get("frame")
                if name == "observe":
                    visible = sensor_packet(packet)
                else:
                    visible = {**visible, "after": sensor_packet(packet)}
                    if (
                        "actual" in visible
                        and "observation" in packet
                        and json.dumps(visible["actual"]) == json.dumps(packet["observation"])
                    ):
                        visible["actual"] = {"same_as": "after.observation"}
            elif name in {"capture", "inspect_candidate"}:
                relative = result.get("artifacts", {}).get("rgb")
            images = [self.image(relative)] if relative else []
            return reply(visible, images)
        except Paused:
            raise
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as failure:
            if isinstance(failure, SessionError) and isinstance(failure.incident, dict):
                incident = failure.incident
                if incident.get("code") == DEADLINE.code:
                    raise Paused(
                        DEADLINE.event(call_id=failure.call_id, seconds_remaining=0)
                    ) from failure
                available = incident.get("available_steps")
                if incident.get("code") == TOO_LONG.code and type(available) is int:
                    return rejected_robot_request(
                        TOO_LONG.hint, TOO_LONG.event(available_steps=available)
                    )
            result = {
                "status": "UNKNOWN",
                "error": type(failure).__name__,
                "reason": "request rejected or failed; no physical success established",
            }
            return reply(result, ok=False)


def rejected_robot_request(reason, event=None):
    """拒绝请求并保留诊断，允许 Agent 在当前预算内修正调用。"""
    result = {"status": "UNKNOWN", "error": "INVALID_ARGUMENT", "reason": reason}
    if event:
        result["incident"] = event.public()
    return reply(result, ok=False)


def session_policy(root, initial=None):
    bridge = Bridge(root)
    initial = initial or {}
    spec = interface(
        bridge.access, vla=initial.get("vla_configured"), learned=initial.get("learned_policies")
    )
    return Policy(
        spec,
        bridge,
        root,
        mode(),
        requires_image=bridge.requires_image,
        before_action=bridge.before,
    )


def run(root, codex="codex", timeout=None, *, model_config=None):
    root = Path(root).resolve()
    initial = command(root, {"command": "context"})
    session = session_policy(root, initial)
    seconds = initial["budget"]["seconds_remaining"]
    if timeout is not None:
        seconds = min(seconds, timeout)
    context = {
        key: initial[key]
        for key in (
            "instruction",
            "robot_spec",
            "capture_resolutions",
            "information_access",
            "budget",
        )
        if key in initial
    }
    prompt = "instruction 是本轮任务原句。首帧随任务提供。\n" + json.dumps(
        context, ensure_ascii=False, separators=(",", ":")
    )
    archive = (
        recording(root, session.spec, None, seconds) if session.handler.snapshots else nullcontext()
    )
    client = ProductClient(codex=codex, model_config=model_config)
    result = None
    started = time.monotonic()
    try:
        client.open()
        with archive as save:
            session.handler.save = save
            result = session.run(client, prompt, timeout=max(1, seconds - 10))
        result["agent_finished"] = session.closed
        result["policy_mode"] = session.mode
    finally:
        client.close()
    model = result.get("model") or client.inherited.get("model") or "unknown"
    usage = result.get("provider_usage") or {}
    request = {
        "base_instructions": session.instructions,
        "prompt": prompt,
        "dynamic_tools": [session.tool],
        "isolation": result["isolation"],
    }
    response = {
        key: result[key]
        for key in ("visible_messages", "tool_transcript", "status", "agent_finished")
    }
    if result.get("provider_error"):
        response["provider_error"] = result["provider_error"]
    response["usage_receipt"] = {
        "snapshot": usage,
        "scope": result.get("provider_usage_scope"),
        "reasoning_effort": result.get("reasoning_effort"),
        "terminal_turn_observed": result["status"] == "completed",
    }
    # An interrupted stream may never send its final usage notification. Preserve
    # its last snapshot for audit, but do not sum that snapshot as complete usage.
    accounted_usage = usage if result["status"] == "completed" else {}
    call = {
        "call_id": "codex-policy-" + result["thread_id"],
        "provider": "codex-cli",
        "model": model,
        "request": request,
        "response": response,
        "error": result.get("error"),
        "usage": {
            "input_tokens": accounted_usage.get("inputTokens"),
            "cached_input_tokens": accounted_usage.get("cachedInputTokens"),
            "output_tokens": accounted_usage.get("outputTokens"),
        },
        "elapsed_s": time.monotonic() - started,
    }
    archive_path = "private/codex-policy-result.json"
    archive = root / archive_path
    # 先原子落盘完整记录；较长的模型往返通过宿主发送用量、状态和归档索引。
    atomic_json(archive, redact({**result, "audit_request": request}))
    envelope = {"call_id": "0" * 32, "tool": "model-call", "args": {"call": call}}
    if len(dumps(envelope).encode()) + 1 > MAX_REQUEST:
        receipt = {"path": archive_path, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
        call["request"] = {"archive": receipt, "section": "audit_request"}
        if call["error"] and len(call["error"]) > 1024:
            call["error"] = call["error"][:1024] + "（完整错误见私有归档）"
        call["response"] = {
            "status": response["status"],
            "agent_finished": response["agent_finished"],
            "usage_receipt": response["usage_receipt"],
            "visible_messages_count": len(response["visible_messages"]),
            "tool_transcript_count": len(response["tool_transcript"]),
            "archive": receipt,
        }
    command(root, {"command": "model-call", "call": call})
    command(root, {"command": "finish"})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case-json")
    parser.add_argument("--codex", default=os.environ.get("ROZ_CODEX_EXECUTABLE", "codex"))
    parser.add_argument("--timeout", type=float)
    args = parser.parse_args()
    model_config = os.environ.get("ROZ_CODEX_MODEL_CONFIG")
    result = run(
        args.run,
        args.codex,
        args.timeout,
        model_config=json.loads(model_config) if model_config is not None else None,
    )
    print(
        json.dumps(
            {
                key: result.get(key)
                for key in ("model", "status", "agent_finished", "error", "provider_usage")
            }
        )
    )
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
