"""离线对照 Astra 实验的公开清单、原生结果摘要、请求统计与回放。"""

import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent


def load(name):
    return json.loads((BASE / name).read_text())


def require(condition, label):
    if not condition:
        raise ValueError(label)


def main():
    tasks = [entry["case"] for entry in load("tasks.json")]
    rows = load("latest.json")
    tokens = load("tokens.json")
    replay = load("replay/index.json")
    videos = {v["case"]: v for v in replay}
    require(len(tasks) == len(rows) == len(tokens) == len(replay) == len(videos) == 40, "任务数")
    require(len({r["plan_id"] for r in rows}) == 1, "混入其他计划")
    model = load("astra.json")["policy"]["codex_model_config"]
    requests = defaultdict(list)
    with (BASE / "requests.csv").open() as stream:
        for entry in csv.DictReader(stream):
            requests[entry["id"]].append(entry)
    require(set(requests) == set(videos) == {c["id"] for c in tasks}, "任务集合")
    for case, row, usage in zip(tasks, rows, tokens, strict=True):
        key = case["id"]
        require(key == row["id"] == usage["id"] and row["seed"] == case["seed"], key)
        require(
            row["model"] == model["model"] and row["effort"] == model["model_reasoning_effort"], key
        )
        calls = requests[key]
        require([int(q["request"]) for q in calls] == list(range(1, row["requests"] + 1)), key)
        for field, col in (
            ("input_tokens", "inputTokens"),
            ("output_tokens", "outputTokens"),
            ("cached_input_tokens", "cachedInputTokens"),
            ("total_tokens", "totalTokens"),
        ):
            require(usage[field] == sum(int(q[col]) for q in calls), key)
        cost = sum(Decimal(q["estimated_usd"]) for q in calls)
        video = videos[key]
        require(cost == Decimal(row["estimated_usd"]) == Decimal(str(video["cost"])), key)
        require(video["result_hash"] == row["result_hash"] == usage["result_hash"], key)
        require(video["native"] == row["native"] and row["native"] in ("PASS", "FAIL"), key)
        require(video["plan_id"] == row["plan_id"] and video["steps"] == row["actions"], key)
        require(video["elapsed"] == row["wall_s"] and video["video"] == f"videos/{key}.mp4", key)
        record = load(f"replay/records/{key}.json")
        require(all(video[k] == value for k, value in record.items()), key)
        path = BASE / "replay" / video["video"]
        require(hashlib.sha256(path.read_bytes()).hexdigest() == video["sha256"], key)
    wins = sum(r["native"] == "PASS" for r in rows)
    total = sum(t["total_tokens"] for t in tokens)
    require(wins == 37 and total == 27981677, "发布数据与实验报告不一致")
    print(f"LIBERO-PRO Astra · {wins}/40 · {total:,} Token · 40 段视频摘要一致")


if __name__ == "__main__":
    main()
