"""只用标准库核验已发布的 BEHAVIOR 抓取记录。"""

import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts/behavior"))
from protocol import MODEL, compare, plan, read, sha


def require(valid, where):
    if not valid:
        raise ValueError(f"核验失败 {where}")


def check():
    root = HERE / "replay"
    frozen = HERE / "plan.json"
    spec = read(frozen)
    require(spec == plan(), "执行源码、依赖提交或计划变化")
    fingerprint = sha(frozen)
    with (HERE / "audit.csv").open(newline="") as f:
        audit = list(csv.DictReader(f))
    require(len(audit) == len(spec["cases"]) == 50, "审计表回合数")
    records = []
    hashes = set()
    videos = set()
    for case, entry in zip(spec["cases"], audit, strict=True):
        task, seed = case["task"], case["seed"]
        d = root / f"{task}-{seed:02}"
        row = read(d / "result.json")
        require(
            sha(d / "result.json") == entry["result_sha256"]
            and row["case"] == case
            and row["plan"] == fingerprint
            and row["model"] == MODEL,
            d,
        )
        require(
            entry["task"] == task
            and int(entry["seed"]) == seed
            and entry["success"] == str(row["success"])
            and int(entry["steps"]) == row["steps"]
            and float(entry["wall_s"]) == round(row["wall_s"], 2),
            d,
        )
        for name in ["rollout.mp4", "commands.jsonl", "witness.json", "reset.json"]:
            require(sha(d / name) == row["files"][name], d / name)
        digest = row["files"]["rollout.mp4"]
        require(digest == entry["video_sha256"] and digest not in hashes, d)
        hashes.add(digest)
        videos.add(d / "rollout.mp4")
        reset = read(d / "reset.json")
        require(
            reset["instance_id"] == seed
            and reset["task_name"] == task
            and reset["instance_mode"] == "train",
            d,
        )
        evidence = read(d / "witness.json")
        step = evidence["success_step"]
        require(
            evidence["task_name"] == task
            and evidence["steps_observed"] == row["steps"]
            and evidence["rule"]["lift_threshold_m"] == 0.005
            and evidence["protocol_success"] is row["success"]
            and evidence["checks"]["held_and_lifted"] is row["success"]
            and (step is not None) == row["success"],
            d,
        )
        require(
            entry["step"] == str(step or "")
            and float(entry["clearance_m"]) == round(evidence["max_clearance_m"], 6),
            d,
        )
        if step is not None:
            require(
                0 < step <= row["steps"]
                and evidence["max_clearance_m"] >= 0.005
                and evidence["checks"]["held"]
                and evidence["checks"]["lifted"],
                d,
            )
        h = hashlib.sha256()
        count = 0
        with gzip.open(d / "steps.jsonl.gz", "rb") as stream:
            for count, line in enumerate(stream, 1):
                h.update(line)
                require(json.loads(line)["step"] == count, d)
        require(h.hexdigest() == row["files"]["steps.jsonl"] and count == row["steps"], d)
        records.append(row)
    require(videos == set(root.rglob("*.mp4")), "视频集合")
    summary = compare(records)
    require(summary == read(HERE / "comparison.json"), "对比表")
    print(json.dumps(summary, indent=2))
    print(
        f"核验通过，{len(records)} 个回合，{len(hashes)} 个不同视频，{sum(r['steps'] for r in records)} 步"
    )


if __name__ == "__main__":
    check()
