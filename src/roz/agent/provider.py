"""用 Codex app-server 启动独立策略会话。宿主通过工具代理提供仿真观测。"""

import base64
import hashlib
import json
import os
import select
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

DISABLED_FEATURES = (
    "shell_tool",
    "unified_exec",
    "view_image",
    "apply_patch_freeform",
    "apps",
    "plugins",
    "memories",
    "memory_tool",
    "multi_agent",
    "multi_agent_v2",
    "browser_use",
    "browser_use_external",
    "browser_use_full_cdp_access",
    "in_app_browser",
    "image_generation",
    "search_tool",
    "tool_search",
    "skill_search",
    "stable_environment_tools",
    "code_mode",
    "code_mode_only",
    "js_repl",
    "agent_message_board",
    "agent_message_board_mcp",
)

TURN_ERROR_CODES = frozenset(
    """
    contextWindowExceeded sessionBudgetExceeded usageLimitExceeded apiKeySpendLimitExceeded
    projectSpendLimitExceeded organizationSpendLimitExceeded rateLimitExceeded flexUnavailable
    serverOverloaded modelNotFound policyCapacityUnavailable cyberPolicy bioPolicy
    misalignmentPolicyViolation tooManyDenials internalServerError unauthorized badRequest
    threadRollbackFailed sandboxError other inferenceHookDenied activeTurnNotSteerable
    httpConnectionFailed responseStreamConnectionFailed responseStreamDisconnected
    responseTooManyFailedAttempts
    """.split()
)


def describe_turn_error(error):
    """只保留协议中的已知错误码和 HTTP 状态，避免把服务端自由文本写进产物。"""
    if not isinstance(error, dict):
        return None
    kind = error.get("codexErrorInfo")
    detail = None
    if isinstance(kind, dict) and len(kind) == 1:
        kind, detail = next(iter(kind.items()))
    if not isinstance(kind, str) or kind not in TURN_ERROR_CODES:
        return None
    result = {"code": kind}
    http_status = detail.get("httpStatusCode") if isinstance(detail, dict) else None
    if type(http_status) is int and 100 <= http_status <= 599:
        result["http_status"] = http_status
    return result


def empty_resource_discovery(item):
    """Codex exposes inert resource discovery even with zero configured servers.

    Accept only a proved empty result. No resource content/read operation is
    admitted, and any nonempty or unrecognized response invalidates the run.
    """
    if item.get("error") or item.get("status") == "failed":
        return True
    result = item.get("result") or {}
    values = []
    if result.get("structuredContent") is not None:
        values.append(result["structuredContent"])
    for block in result.get("content", []):
        if block.get("type") != "text":
            return False
        try:
            values.append(json.loads(block.get("text", "")))
        except (ValueError, TypeError):
            return False
    if not values:
        return False
    for value in values:
        if not isinstance(value, dict) or set(value) - {
            "resources",
            "resourceTemplates",
            "resource_templates",
            "nextCursor",
        }:
            return False
        if any(child not in ([], None, "") for child in value.values()):
            return False
    return True


MODEL_CONFIG_FIELDS = ("model", "model_reasoning_effort", "model_reasoning_summary")


def clean_profile(path, original, model_config=None):
    """沿用本机认证，评测配置优先使用冻结的模型和推理设置。"""
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            raise ValueError("install the agent extra for TOML support on Python 3.10") from None
    path = Path(path)
    original = Path(original)
    auth = original / "auth.json"
    if not auth.is_file():
        raise ValueError("existing noninteractive Codex CLI authentication is required")
    config = (
        tomllib.loads((original / "config.toml").read_text())
        if (original / "config.toml").exists()
        else {}
    )
    if model_config is None:
        inherited = {key: config[key] for key in MODEL_CONFIG_FIELDS if key in config}
    else:
        if (
            not isinstance(model_config, dict)
            or not model_config.get("model")
            or set(model_config) - set(MODEL_CONFIG_FIELDS)
            or any(not isinstance(value, str) or not value for value in model_config.values())
        ):
            raise ValueError("冻结的 Codex 模型配置须包含有效的模型名称和推理设置")
        inherited = dict(model_config)
    if config.get("model_provider", "openai") != "openai":
        raise ValueError("this policy adapter requires the existing built-in OpenAI CLI provider")
    lines = [key + " = " + json.dumps(value) for key, value in inherited.items()]
    lines += [
        'approval_policy = "never"',
        'sandbox_mode = "read-only"',
        'web_search = "disabled"',
        "project_doc_max_bytes = 0",
        "[features]",
    ]
    # 只继承系统代理开关，不引入用户的工具、插件或其他功能设置。
    if config.get("features", {}).get("respect_system_proxy") is True:
        lines.append("respect_system_proxy = true")
    lines += [key + " = false" for key in DISABLED_FEATURES]
    lines += [
        "[tools.update_plan]",
        "enabled = false",
        "[tools.experimental_request_user_input]",
        "enabled = false",
    ]
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)
    (path / "auth.json").symlink_to(auth)
    (path / "config.toml").write_text("\n".join(lines) + "\n")
    return inherited


def initial_input(reply, images=None):
    """把公开 observe 回包转成首轮输入。宿主存档、路径及其余字段不进入请求。"""
    if reply.get("success") is not True:
        raise ValueError("初始观察失败，本轮未启动")
    items = reply.get("contentItems", [])
    if not items or items[0].get("type") != "inputText":
        raise ValueError("初始观察缺少公开状态")
    state = items[0]["text"]
    if not isinstance(state, str) or not isinstance(json.loads(state), dict):
        raise ValueError("初始观察状态无效")
    return [
        {"type": "text", "text": "初始 observe 回执（已计入预算）\n" + state},
        *camera_input(items[1:], images),
    ]


def camera_input(items, images=None):
    """只从获准回包提取有序 PNG。不能借图片路径读取宿主文件。"""
    result = []
    for item in items:
        url = item.get("imageUrl")
        if (
            item.get("type") != "inputImage"
            or not isinstance(url, str)
            or not url.startswith("data:image/png;base64,")
        ):
            raise ValueError("观察只接受会话内的 PNG 图像")
        image = base64.b64decode(url.split(",", 1)[1], validate=True)
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("观察图像不是 PNG")
        if images is not None:
            # 与 policy-frames 同名。只索引实际发送的图片，不在交互记录中重复保存大图。
            images.append(hashlib.sha256(image).hexdigest() + ".png")
        result.append({"type": "image", "url": url})
    return result


def delivery(reply):
    """只统计实际发送给客户端的公开回包，采集帧和模型用量单独核算。"""
    items = reply.get("contentItems", ())
    return {
        "images": sum(i["type"] == "inputImage" for i in items),
        "text_bytes": sum(
            len(i["text"].encode("utf-8")) for i in items if i["type"] == "inputText"
        ),
    }


class ProductClient:
    def __init__(self, codex="codex", original_home=None, *, model_config=None):
        self.codex = codex
        self.model_config = model_config
        self.original_home = Path(
            original_home or os.environ.get("CODEX_HOME", Path.home() / ".codex")
        )
        self.temporary = None
        self.process = None
        self.buffer = b""
        self.sequence = 0
        self.pending = []
        self.inherited = {}

    def open(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="roz-product-policy-")
        root = Path(self.temporary.name)
        profile = root / "profile"
        cwd = root / "workspace"
        cwd.mkdir()
        self.cwd = cwd
        self.inherited = clean_profile(profile, self.original_home, self.model_config)
        allowed = (
            "PATH",
            "HOME",
            "LANG",
            "LC_ALL",
            "TMPDIR",
            "XDG_RUNTIME_DIR",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "no_proxy",
        )
        env = {key: os.environ[key] for key in allowed if key in os.environ}
        env["CODEX_HOME"] = str(profile)
        self.process = subprocess.Popen(
            [self.codex, "app-server", "--strict-config", "--listen", "stdio://"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
        )
        self.request(
            "initialize",
            {
                "clientInfo": {"name": "roz-product-coding-policy", "version": "0.2"},
                "capabilities": {"experimentalApi": True},
            },
        )
        self.send({"method": "initialized"})
        return self

    def send(self, *messages):
        """每条消息仍单独成行，相邻的附图请求和工具回复一起写入。"""
        data = "".join(json.dumps(message, ensure_ascii=False) + "\n" for message in messages)
        self.process.stdin.write(data.encode())
        self.process.stdin.flush()

    def check_cancelled(self):
        # 可选取消信号由评测宿主设置，仍由当前线程回收会话并封存用量。
        cancel = getattr(self, "cancel_event", None)
        if cancel is not None and cancel.is_set():
            raise InterruptedError("宿主已停止等待模型")

    def read(self, deadline):
        while True:
            self.check_cancelled()
            if b"\n" in self.buffer:
                line, self.buffer = self.buffer.split(b"\n", 1)
                return json.loads(line)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("model-policy deadline")
            readable, _, _ = select.select(
                [self.process.stdout, self.process.stderr], [], [], min(0.5, remaining)
            )
            if self.process.stderr in readable:
                # Drain diagnostics without storing arbitrary account/provider text.
                os.read(self.process.stderr.fileno(), 65536)
            if self.process.stdout in readable:
                chunk = os.read(self.process.stdout.fileno(), 65536)
                if not chunk:
                    raise ConnectionError("product app-server closed")
                self.buffer += chunk

    def request(self, method, params, timeout=45, *, tool_reply=None):
        self.sequence += 1
        identifier = self.sequence
        messages = [{"id": identifier, "method": method, "params": params}]
        if tool_reply is not None:
            messages.append(tool_reply)
        self.send(*messages)
        deadline = time.monotonic() + timeout
        while True:
            value = self.read(deadline)
            if value.get("id") == identifier and "method" not in value:
                if "error" in value:
                    raise RuntimeError("app-server rejected " + method)
                return value.get("result")
            self.pending.append(value)

    def send_reply(self, identifier, reply, thread, turn, deadline, images=None):
        """同回合附图，工具只返回结构化状态。任何一步失败均不重放动作。"""
        items = reply.get("contentItems", [])
        if items and items[0].get("type") != "inputText":
            raise ValueError("图像缺少公开回执")
        if len(items) > 1:
            if not turn:
                raise ValueError("图像缺少有效回合")
            # 工具仍在等待时绑定本轮，图片只传一次，不能误投给后续回合。
            params = {
                "threadId": thread,
                "expectedTurnId": turn,
                "input": camera_input(items[1:], images),
            }
            self.check_cancelled()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("model-policy deadline")
            # 相机和工具状态对应同一次操作。分开发送会让模型在只收到图片时多等一轮。
            # 收到本回合的确认前，后续请求只入队，不能执行。
            public = {"success": reply["success"], "contentItems": items[:1]}
            ack = self.request(
                "turn/steer",
                params,
                timeout=min(remaining, 45),
                tool_reply={"id": identifier, "result": public},
            )
            if not ack or ack.get("turnId") != turn:
                raise RuntimeError("图像回执与当前回合不符")
            return
        self.send({"id": identifier, "result": reply})

    def run(
        self,
        prompt,
        base_instructions,
        tools,
        handler,
        timeout=600,
        max_tools=250,
        *,
        initial_observation=False,
        interactions=None,
    ):
        from roz.checks.common import budget
        from roz.checks.common.model_stream import disconnected
        from roz.checks.schema import Paused

        start = time.monotonic()
        deadline = start + timeout
        pinned = {"model": self.model_config["model"]} if self.model_config is not None else {}
        developer = "Use only the declared product tools. No other data source is authorized."
        session = self.request(
            "thread/start",
            {
                "cwd": str(self.cwd),
                "ephemeral": True,
                "experimentalRawEvents": False,
                "baseInstructions": base_instructions,
                "developerInstructions": developer,
                "dynamicTools": tools,
                "environments": [],
                "approvalPolicy": "never",
                "sandbox": "read-only",
                **pinned,
            },
        )
        thread = session["thread"]["id"]
        model = session.get("model")
        effort = session.get("reasoningEffort")
        if pinned and model != pinned["model"]:
            raise RuntimeError(f"在线推理未开始。声明模型 {pinned['model']}，服务返回 {model}")
        expected_effort = (self.model_config or {}).get("model_reasoning_effort")
        if expected_effort is not None and effort != expected_effort:
            raise RuntimeError(f"在线推理未开始。声明推理强度 {expected_effort}，服务返回 {effort}")
        turn_id = None
        if interactions is not None:
            interactions.start(prompt, base_instructions, developer, tools)
        transcript = []
        usage = None
        usage_events = []
        text = []
        calls = 0
        status = "unknown"
        error = None
        provider_error = None
        terminal_received = False
        violation = None
        seen_types = set()
        last_tool_reply = None
        declared = {tool["name"] for tool in tools}
        token = budget.deadline.set(deadline)
        incident = call_id = None
        receipt = handling = False

        def invoke(name, args, origin):
            nonlocal calls, handling
            self.check_cancelled()
            budget.guard_deadline()
            if calls >= max_tools:
                raise RuntimeError("product tool-call cap exceeded")
            if name not in declared:
                raise RuntimeError("undeclared tool requested")
            calls += 1
            received_at = time.monotonic()
            if interactions is not None:
                interactions.add(
                    "request",
                    received_at - start,
                    request=calls,
                    origin=origin,
                    tool=name,
                    arguments=args,
                    call_id=call_id,
                )
            handling = True
            response, record = handler(name, args)
            handling = False
            handled_at = time.monotonic()
            timing = dict(
                received_offset_s=received_at - start,
                host_handling_s=handled_at - received_at,
                since_previous_reply_s=None
                if last_tool_reply is None
                else received_at - last_tool_reply,
            )
            entry = dict(origin=origin, tool=name, arguments=args, reply=record, timing=timing)
            transcript.append(entry)
            return response, entry, handled_at

        try:
            inputs = [{"type": "text", "text": prompt}]
            if initial_observation:
                # 仍经适配器权限、记录和计数路径。首帧不需要模型先发起一次空查询。
                observation, first, ready = invoke(
                    "robot", {"command": "observe", "payload": {}}, "host"
                )
                images = [] if interactions is not None else None
                inputs.extend(initial_input(observation, images))
                self.check_cancelled()
                budget.guard_deadline()
            started = self.request("turn/start", {"threadId": thread, "input": inputs})
            turn_id = ((started or {}).get("turn") or {}).get("id")
            if initial_observation:
                last_tool_reply = time.monotonic()
                first["timing"]["reply_send_s"] = last_tool_reply - ready
                first["delivery"] = delivery(observation)
                if interactions is not None:
                    interactions.add(
                        "feedback",
                        last_tool_reply - start,
                        request=calls,
                        channel="turn/start",
                        success=True,
                        text=inputs[1]["text"],
                        images=images,
                    )
                if first["delivery"]["images"]:
                    first["image_channel"] = "turn/start"
            while True:
                self.check_cancelled()
                value = self.pending.pop(0) if self.pending else self.read(deadline)
                method = value.get("method")
                params = value.get("params", {})
                if method == "item/tool/call" and "id" in value:
                    arguments = params.get("arguments", {})
                    if isinstance(arguments, str):
                        arguments = json.loads(arguments)
                    call_id, receipt = value["id"], False
                    reply, entry, handled_at = invoke(params.get("tool"), arguments, "model")
                    receipt = True
                    images = [] if interactions is not None else None
                    self.send_reply(call_id, reply, thread, turn_id, deadline, images)
                    last_tool_reply = time.monotonic()
                    entry["timing"]["reply_send_s"] = last_tool_reply - handled_at
                    entry["delivery"] = delivery(reply)
                    if entry["delivery"]["images"]:
                        entry["image_channel"] = "turn/steer"
                    if interactions is not None:
                        items = reply.get("contentItems") or []
                        interactions.add(
                            "feedback",
                            last_tool_reply - start,
                            request=calls,
                            channel="turn/steer" if images else "tool",
                            success=reply.get("success"),
                            text=items[0].get("text") if items else None,
                            images=images,
                        )
                elif method in ("item/started", "item/completed"):
                    item = params.get("item", {})
                    seen_types.add(item.get("type", "unknown"))
                    if (
                        item.get("type") == "mcpToolCall"
                        and item.get("server") == "codex"
                        and item.get("tool")
                        in ("list_mcp_resources", "list_mcp_resource_templates")
                    ):
                        if method == "item/completed":
                            if not empty_resource_discovery(item):
                                violation = {
                                    "type": "nonempty_resource_discovery",
                                    "tool": item["tool"],
                                }
                                raise RuntimeError("unexpected resource source exposed")
                            transcript.append(
                                {
                                    "tool": item["tool"],
                                    "arguments": item.get("arguments"),
                                    "reply": {
                                        "scope": "inert builtin discovery; configured servers/resources empty"
                                    },
                                }
                            )
                        continue
                    allowed_item = (
                        item.get("type")
                        in ("userMessage", "agentMessage", "reasoning", "contextCompaction")
                        or item.get("type") == "dynamicToolCall"
                        and item.get("tool") in declared
                    )
                    if not allowed_item:
                        violation = {k: item.get(k) for k in ("type", "server", "tool", "name")}
                        raise RuntimeError("unexpected non-product tool: " + item["type"])
                    if method == "item/completed" and item.get("type") == "agentMessage":
                        text.append(item.get("text", ""))
                        if interactions is not None:
                            interactions.add("message", time.monotonic() - start, text=text[-1])
                    elif method == "item/completed" and item.get("type") == "contextCompaction":
                        if interactions is not None:
                            interactions.add("compaction", time.monotonic() - start)
                elif method == "thread/tokenUsage/updated":
                    snapshot = params.get("tokenUsage") or {}
                    usage = snapshot.get("total")
                    # 逐请求回执仅用于离线成本审计，累计用量不重复计价。
                    usage_events.append(
                        {
                            "elapsed_s": time.monotonic() - start,
                            "last": snapshot.get("last"),
                            "total": usage,
                        }
                    )
                    if interactions is not None:
                        interactions.usage(usage_events[-1])
                elif method == "turn/completed":
                    turn = params.get("turn", {})
                    terminal_received = True
                    status = turn.get("status", "unknown")
                    if status != "completed":
                        error = "provider turn " + status
                        provider_error = describe_turn_error(turn.get("error"))
                        if provider_error:
                            error += " (" + provider_error["code"] + ")"
                    break
                elif "id" in value and "method" in value:
                    self.send(
                        {
                            "id": value["id"],
                            "error": {"code": -32601, "message": "unsupported product request"},
                        }
                    )
        except Exception as failure:
            # 工具内部的连接异常不等同于模型断流。回执只表示宿主已返回。
            if isinstance(failure, Paused):
                incident = failure.event
            elif not handling and isinstance(failure, (ConnectionError, EOFError)):
                incident = disconnected(terminal_received, call_id, receipt)
            elif not handling and isinstance(failure, TimeoutError):
                incident = budget.check_time(deadline - time.monotonic())
            if incident and incident.rule == budget.DEADLINE:
                incident = budget.DEADLINE.event(
                    **incident.evidence, last_call_id=call_id, receipt=receipt
                )
            status = "failed"
            error = type(failure).__name__ + ": " + str(failure)
        finally:
            budget.deadline.reset(token)
            if turn_id and not terminal_received:
                try:
                    self.send(
                        {
                            "method": "turn/interrupt",
                            "id": 999999,
                            "params": {"threadId": thread, "turnId": turn_id},
                        }
                    )
                except (OSError, ValueError):
                    pass
        return {
            "thread_id": thread,
            "model": model,
            "reasoning_effort": effort,
            "inherited_model_config": self.inherited,
            "status": status,
            "error": error,
            "provider_error": provider_error,
            **({"incident": incident.host()} if incident else {}),
            "visible_messages": text,
            "tool_transcript": transcript,
            "provider_usage": usage,
            "usage_events": usage_events,
            "provider_usage_scope": (
                "last cumulative receipt at observed turn completion; billing not attested"
                if status == "completed"
                else "last received cumulative snapshot only; interrupted usage may be higher"
            ),
            "elapsed_s": time.monotonic() - start,
            "protocol_violation": violation,
            "observed_item_types": sorted(seen_types),
            "isolation": {
                "fresh_profile": True,
                "fresh_ephemeral_thread": True,
                "environments": [],
                "disabled_features": list(DISABLED_FEATURES),
                "project_doc_max_bytes": 0,
                "resource_discovery": "inert builtins may appear; only verified empty results admitted, no resource read",
                "information_scope": "robot data via broker; unapproved builtin calls invalidate episode; foundation-model pretraining remains",
            },
        }

    def close(self):
        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                stream.close()
        if self.temporary is not None:
            self.temporary.cleanup()


def launcher_fingerprint(codex="codex", *, model_config=None):
    """Fingerprint the actual owned CLI executable chain and public model config.

    Reads neither authentication content nor provider account identifiers. No
    model inference is started. A changed CLI/model configuration breaks freeze.
    """
    from roz.runtime.processes import observe_owned

    executable = shutil.which(codex)
    if executable is None:
        raise ValueError("declared Codex launcher is unavailable")
    executable = str(Path(executable).absolute())
    client = ProductClient(codex=executable, model_config=model_config)
    try:
        client.open()
        paths = {Path(executable).resolve()}
        for pid in observe_owned(client.process.pid):
            try:
                paths.add(Path("/proc/" + str(pid) + "/exe").resolve(strict=True))
            except OSError:
                raise ValueError("cannot fingerprint owned Codex executable") from None
        hashes = {}
        for path in sorted(paths):
            sha = hashlib.sha256()
            with path.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    sha.update(chunk)
            hashes[str(path)] = sha.hexdigest()
        version = subprocess.run(
            [executable, "--version"], capture_output=True, text=True, timeout=15, check=True
        ).stdout.strip()
        if not version.startswith("codex-cli "):
            raise ValueError("unexpected Codex version receipt")
        return {
            "launcher": executable,
            "version": version,
            "executable_sha256": hashes,
            "public_model_config": client.inherited,
            "scope": "client executable/configuration fingerprint; server weights are not locally attested",
        }
    finally:
        client.close()
