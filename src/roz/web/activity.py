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
            if not isinstance(call, dict) or redact(call.get("arguments")) != args:
                clocks = []
                break
            timing = call.get("timing") or {}
            clocks.append(
                dict(
                    request=request["request"],
                    at=number(timing.get("received_offset_s")),
                    wait=number(timing.get("since_previous_reply_s")),
                    handling=number(timing.get("host_handling_s")),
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


def native_activity(root, log):
    """只从已结束回合的标准回执读取，不打开回执内的文件路径。"""
    filename = {"behavior": "policy.json", "robotwin": "agent.json", "robodojo": "receipt.json"}
    try:
        agent = read(root, filename[log.benchmark])
        if agent.get("status") == "completed":
            return activity(agent, log.requests)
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
