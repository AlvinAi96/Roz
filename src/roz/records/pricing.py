"""逐请求估算 Astra Standard 等效 API 美元成本，不接触模型或账号。"""

import argparse
import json
from decimal import Decimal
from pathlib import Path

FIELDS = (
    "inputTokens",
    "cachedInputTokens",
    "cacheWriteInputTokens",
    "outputTokens",
    "reasoningOutputTokens",
    "totalTokens",
)


def counters(receipt):
    """保留缺失与零的区别，避免把未知用量当作免费。"""
    if not isinstance(receipt, dict) or any(
        type(receipt.get(k)) is not int or receipt[k] < 0 for k in FIELDS
    ):
        raise ValueError("回执缺字段或计数无效")
    return tuple(receipt[k] for k in FIELDS)


def costs(agent):
    """按单次输入判断长上下文。累计值只作对账，不重复计价。"""
    if agent.get("model") != "gpt-6.3-astra" or agent.get("status") != "completed":
        raise ValueError("需要完整的 GPT-6.3 Astra 回合")
    previous = (0,) * len(FIELDS)
    rows = []
    for event in agent["usage_events"]:
        current = counters(event["total"])
        if current == previous:
            continue
        delta = tuple(a - b for a, b in zip(current, previous))
        if delta != counters(event["last"]):
            raise ValueError("逐请求与累计增量不符，无法可靠区分上下文档位")
        inp, cached, written, out, reasoning, total = delta
        if total != inp + out or cached + written > inp or reasoning > out:
            raise ValueError("Token 分类与总数不符")
        long = inp > 272000
        # 美元/百万 Token。写入采用 30 分钟档，按回执中单独列出的写入量计算。
        rate, read, write, generated = (16, "0.8", 20, 60) if long else (8, "0.4", 10, 40)
        amount = (
            (inp - cached - written) * rate
            + cached * Decimal(read)
            + written * write
            + out * generated
        )
        rows.append(
            dict(
                request=len(rows) + 1,
                long_context=long,
                estimated_usd=str(amount / 1000000),
                **dict(zip(FIELDS, delta)),
            )
        )
        previous = current
    if not rows or previous != counters(agent["provider_usage"]):
        raise ValueError("缺少有效请求或最终回执不一致")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    data = costs(json.loads(args.receipt.read_text()))
    print(
        json.dumps(
            dict(requests=data, estimated_usd=str(sum(Decimal(r["estimated_usd"]) for r in data))),
            indent=2,
        )
    )
