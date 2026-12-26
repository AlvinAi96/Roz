"""在线编程策略。模型只能通过受控的 robot 工具观察和操作仿真。"""

import argparse
import base64
import hashlib
import json
import os
import time
from pathlib import Path

from roz.agent.provider import ProductClient
from roz.agent.queries import (
    PLAN_TOOLS,
    compare_candidates,
    observation_for_model,
    query_batch,
    result_for_model,
)
from roz.benchmarks.libero.adapter import (
    BASE,
    model_tool,
    enabled_tools,
    direct_tools,
    session_tools,
    instructions,
)
from roz.runtime.policy import ObservationImages, mode
from roz.records.accounting import redact
from roz.records.store import atomic_json, dumps
from roz.runtime.access import public_artifact
from roz.runtime.client import MAX_REQUEST, SessionError, command
from roz.checks.common.access import denied
from roz.checks.common.budget import DEADLINE, TOO_LONG, guard_deadline
from roz.checks.schema import Paused


class RobotBroker:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.finished = False
        self.mode = mode()
        self.observation_images = ObservationImages()
        self.tool = model_tool(self.mode)
        self.access = json.loads((self.root / "run.json").read_text()).get("information_access", {})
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
        }, hashlib.sha256(data).hexdigest()

    def handle(self, name, arguments):
        if name != "robot" or not isinstance(arguments, dict):
            raise ValueError("unexpected product request")
        operation = arguments.get("command")
        payload = arguments.get("payload", {})
        permitted = direct_tools(self.access)
        if self.finished:
            return rejected_robot_request("已封存")
        commands = self.tool["inputSchema"]["properties"]["command"]["enum"]
        if event := denied(operation, commands):
            return rejected_robot_request("命令未声明，请使用 robot 接口支持的命令", event)
        if not isinstance(payload, dict):
            return rejected_robot_request("payload 必须是对象")
        resend = False
        if operation != "observe":
            self.observation_images.update()
        elif "resend" in payload:
            if type(payload["resend"]) is not bool:
                return rejected_robot_request("resend 必须是布尔值")
            payload = dict(payload)
            resend = payload.pop("resend")
        if operation == "tool":
            tool = payload.get("name")
            if event := denied(tool, permitted):
                return rejected_robot_request("工具未开放。动作工具需在受限程序内调用", event)
        # 命令名由宿主最后填写，禁止用模型传入的同名字段覆盖。
        try:
            if operation == "compare_candidates":
                return compare_candidates(payload, self.handle)
            if operation == "batch":
                return query_batch(payload, self.handle)
            include_waypoints = False
            visual = not self.access.get("privileged", False)
            tool_arguments = payload.get("arguments")
            if (
                operation == "tool"
                and payload.get("name") in PLAN_TOOLS
                and isinstance(tool_arguments, dict)
            ):
                tool_arguments = dict(tool_arguments)
                include_waypoints = tool_arguments.pop("include_waypoints", False)
                if type(include_waypoints) is not bool:
                    raise ValueError("include_waypoints 必须是布尔值")
                if visual:
                    tool_arguments["check_collisions"] = False
                payload = {**payload, "arguments": tool_arguments}
            if operation == "execute" and self.mode == "tool_only":
                # 单工具对照仍经程序令牌、估步和预算入口，模型不能提交源码。
                segment = payload.get("segment")
                if not isinstance(segment, dict) or set(segment) != {
                    "id",
                    "estimated_actions",
                    "operation",
                }:
                    return rejected_robot_request("请在阶段内指定单个操作")
                item = segment["operation"]
                if not isinstance(item, dict) or set(item) != {"name", "arguments"}:
                    return rejected_robot_request("单次操作需提供名称和参数")
                tool, params = item["name"], item["arguments"]
                if not isinstance(tool, str) or tool not in enabled_tools(self.access):
                    return rejected_robot_request("操作未开放")
                if not isinstance(params, dict) or not all(
                    isinstance(k, str) and k.isidentifier() for k in params
                ):
                    return rejected_robot_request("参数名无效")
                args = ", ".join(f"{k}={v!r}" for k, v in params.items())
                payload = {
                    "segment": dict(
                        id=segment["id"],
                        estimated_actions=segment["estimated_actions"],
                        code=f"result = {tool}({args})",
                    )
                }
            if operation == "execute" and visual and isinstance(payload.get("segment"), dict):
                segment = {"preconditions": [], "postconditions": [], **payload["segment"]}
                payload = {**payload, "segment": {**segment, "visual_execution": True}}
            guard_deadline()
            result = command(self.root, {**payload, "command": operation})
            if operation == "finish":
                self.finished = True
            visible = (
                result_for_model(payload.get("name"), result, include_waypoints=include_waypoints)
                if operation == "tool"
                else observation_for_model(operation, result)
            )
            items = [
                {
                    "type": "inputText",
                    "text": json.dumps(visible, ensure_ascii=False, separators=(",", ":")),
                }
            ]
            record = {"result": result}
            relative = (
                result.get("frame")
                if operation == "observe"
                else (result.get("observation") or {}).get("frame")
                if operation == "execute"
                else result.get("artifacts", {}).get("rgb")
                if operation == "tool" and payload.get("name") in {"capture", "inspect_candidate"}
                else None
            )
            if relative:
                item, sha = self.image(relative)
                notice = (
                    self.observation_images.update(sha, resend=resend)
                    if operation == "observe"
                    else {}
                )
                if notice:
                    items[0]["text"] = json.dumps({**visible, **notice}, ensure_ascii=False)
                    record.update(notice)
                else:
                    items.append(item)
                    record["inline_image"] = {"artifact": relative, "sha256": sha}
            elif operation == "observe":
                self.observation_images.update()
            return {"success": True, "contentItems": items}, record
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
            return {
                "success": False,
                "contentItems": [{"type": "inputText", "text": json.dumps(result)}],
            }, result


def rejected_robot_request(reason, event=None):
    """拒绝请求并保留诊断，允许 Agent 在当前预算内修正调用。"""
    result = {"status": "UNKNOWN", "error": "INVALID_ARGUMENT", "reason": reason}
    if event:
        result["incident"] = event.public()
    return {
        "success": False,
        "contentItems": [{"type": "inputText", "text": json.dumps(result, ensure_ascii=False)}],
    }, result


def run(root, codex="codex", timeout=None, *, model_config=None):
    root = Path(root).resolve()
    broker = RobotBroker(root)
    initial = command(root, {"command": "context"})
    seconds = initial["budget"]["seconds_remaining"]
    if timeout is not None:
        seconds = min(seconds, timeout)
    enabled = session_tools(
        broker.access, vla=initial.get("vla_configured"), learned=initial.get("learned_policies")
    )
    prompt = (
        instructions(enabled, broker.mode)
        + "\n初始 context 与 observe 已提供，instruction 是本轮任务原句。\n"
        + json.dumps(initial, ensure_ascii=False, separators=(",", ":"))
    )
    if "run_vla" in enabled:
        prompt += "\n复杂接触可按本轮声明调用 run_vla(instruction, max_steps=15)。用当前任务或局部动作指令，查看实际步数与新观测后继续。"
    if {"search_experience", "save_experience"} <= enabled:
        prompt += '\n操作者显式启用了 task_prior. search_experience(query,context=null,limit=5) 和 save_experience(summary,conditions,evidence_events,approach="",possible_cause="",caveats="",scope="backend") 可用。通用条目需要匹配硬件，历史结果不能代替当前验证。'
    client = ProductClient(codex=codex, model_config=model_config)
    result = None
    started = time.monotonic()
    try:
        client.open()
        result = client.run(
            prompt,
            BASE,
            [broker.tool],
            broker.handle,
            timeout=max(1, seconds - 10),
            initial_observation=True,
        )
        result["agent_finished"] = broker.finished
        result["policy_mode"] = broker.mode
    finally:
        client.close()
    model = result.get("model") or client.inherited.get("model") or "unknown"
    usage = result.get("provider_usage") or {}
    request = {
        "base_instructions": BASE,
        "prompt": prompt,
        "dynamic_tools": [broker.tool],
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
    if not broker.finished:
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
