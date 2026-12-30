"""提取回放用时和用量。浏览器不能下载原始模型会话。"""

from decimal import Decimal

from roz.records.pricing import costs
from roz.records.redaction import redact
from roz.web.outcomes import number, read, text


def valid_usage(row):
    return (
        number(row["at"]) is not None
        and all(
            type(row[key]) is int and row[key] >= 0
            for key in ("tokens", "input", "output", "cached")
        )
        and row["input"] + row["output"] == row["tokens"]
        and row["cached"] <= row["input"]
    )


def usage(agent):
    """按累计计数去重，避免重复统计相同的用量回执。"""
    rows = []
    previous = 0
    for event in agent.get("usage_events") or ():
        if not isinstance(event, dict) or not isinstance(event.get("total"), dict):
            return []
        total = number(event["total"].get("totalTokens"))
        last = event.get("last")
        if total == previous:
            continue
        if total is None or total < previous or not isinstance(last, dict):
            return []
        if total - previous != last.get("totalTokens"):
            return []
        row = dict(
            at=number(event.get("elapsed_s")),
            tokens=total - previous,
            input=number(last.get("inputTokens")),
            output=number(last.get("outputTokens")),
            cached=number(last.get("cachedInputTokens")),
        )
        if not valid_usage(row) or (rows and row["at"] < rows[-1]["at"]):
            return []
        rows.append(row)
        previous = total
    if previous != (agent.get("provider_usage") or {}).get("totalTokens"):
        return []
    return rows


def public_reply(call, request):
    """只取实际交付给 Agent 的工具反馈，不包括会话设置、提示或宿主记录。"""
    response = call.get("reply")
    if not isinstance(response, dict):
        return None
    fields = {"policy_budget", "error", "images_unchanged", "hint"}
    for op in request["operations"]:
        fields.update(op.get("receipt", {}))
    fields.update(
        {
            "execute": {"result", "calls", "last", "stopped"},
            "batch": {"results", "calls", "last", "stopped"},
            "tool": {"calls", "last"},
            "finish": {"closed"},
            "plan": {"stages"},
        }.get(request["command"], ())
    )
    return {key: value for key, value in response.items() if key in fields}


def activity(agent, requests):
    """只有完整对上指令和参数才能按请求显示时钟。模型用量自有时间轴。"""
    transcript = agent.get("tool_transcript") or []
    clocks = []
    if len(transcript) == len(requests):
        for call, request in zip(transcript, requests):
            args = dict(command=request["command"], payload=request["payload"])
            if (
                not isinstance(call, dict)
                or call.get("origin") not in ("host", "model")
                or redact(call.get("arguments")) != args
            ):
                clocks = []
                break
            timing = call.get("timing") or {}
            sent = [
                number(timing.get(key))
                for key in ("received_offset_s", "host_handling_s", "reply_send_s")
            ]
            clocks.append(
                dict(
                    request=request["request"],
                    at=sent[0],
                    sent=sum(sent) if None not in sent else None,
                    wait=number(timing.get("since_previous_reply_s")),
                    handling=sent[1],
                    host=call.get("origin") == "host",
                    reply=public_reply(call, request),
                    images=number((call.get("delivery") or {}).get("images")),
                )
            )
    tokens = usage(agent)
    model = text(agent.get("model"))
    total = agent.get("provider_usage") or {}
    usd = None
    if tokens:
        try:
            prices = costs(agent)
        except (KeyError, ValueError, TypeError):
            pass
        else:
            usd = float(sum(Decimal(p["estimated_usd"]) for p in prices))
    messages = (
        [s for s in agent.get("visible_messages") or [] if isinstance(s, str)] if clocks else []
    )
    return redact(
        dict(
            model=model,
            requestTimes=clocks,
            usage=tokens,
            tokens=number(total.get("totalTokens")),
            usd=usd,
            messages=messages,
            session_s=number(agent.get("elapsed_s")),
            effort=text(agent.get("reasoning_effort")),
        )
    )


def interaction_summary(private, log, messages):
    """交互记录只补充已核对的数字。提示、图片路径和私有事件不进网页。"""
    if private.is_symlink() or not (private / "interactions.json").is_file():
        return {}
    try:
        data = read(private, "interactions.json")
        limit = data["limits"]["calls"]
        requests = data["counts"]["requests"]
        operations = data["counts"]["operations"]
        submitted = [e for e in data["events"] if e["kind"] == "request"]
        if (
            data.get("schema") == "roz.interactions.v1"
            and data["benchmark"] == log.benchmark
            and data["status"] == "completed"
            and all(type(x) is int for x in (limit, requests, operations))
            and len(submitted) == requests <= limit
            and [e["request"] for e in submitted] == list(range(1, requests + 1))
            and operations == sum(len(r["operations"]) for r in log.requests) <= limit
            and all(
                submitted[r["request"] - 1]["arguments"]
                == {"command": r["command"], "payload": r["payload"]}
                for r in log.requests
            )
        ):
            result = dict(
                limits=dict(calls=limit), counts=dict(requests=requests, operations=operations)
            )
            replies = [e for e in data["events"] if e["kind"] == "message"]
            times = [number(e.get("at")) for e in replies]
            if (
                messages
                and [e.get("text") for e in replies] == messages
                and None not in times
                and times == sorted(times)
            ):
                result["messageTimes"] = times
            return result
    except (KeyError, IndexError, ValueError, OSError, TypeError, AttributeError, RecursionError):
        pass
    return {}


def recorded_activity(root, log):
    """只从已结束回合的标准回执读取，不打开回执内的文件路径。"""
    filename = {"behavior": "policy.json", "robotwin": "agent.json", "robodojo": "receipt.json"}
    private = root / "private"
    try:
        if log.benchmark == "libero":
            if private.is_symlink():
                return {}
            agent = read(private, "codex-policy-result.json")
        else:
            agent = read(root, filename[log.benchmark])
        if agent.get("status") == "completed":
            summary = activity(agent, log.requests)
            summary.update(interaction_summary(private, log, summary["messages"]))
            return summary
    except (KeyError, ValueError, OSError, TypeError, AttributeError):
        pass
    return {}


def recorded_usage(values):
    """独立封存的批次可附带逐次用量。只接受时间与计数，不转发清单中的其他字段。"""
    fields = ("at", "tokens", "input", "output", "cached")
    if not isinstance(values, list):
        raise ValueError("回放用量必须为列表")
    rows = []
    for entry in values:
        if not isinstance(entry, dict):
            raise ValueError("用量记录格式错误")
        row = {k: number(entry.get(k)) for k in fields}
        if not valid_usage(row) or (rows and row["at"] < rows[-1]["at"]):
            raise ValueError("用量记录不一致")
        rows.append(row)
    return rows
