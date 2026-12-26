"""打印评测清单。只读任务定义，不启动仿真或模型。"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from roz import settings
from scripts.robodojo.catalog import COUNTS, manifest

ROOT = Path(__file__).resolve().parents[1]
SIZES = {"libero": 40, "robotwin": 50, "robodojo": 34, "behavior": 50}


def read(relative):
    return settings.read(ROOT / relative)


def inventory(*, standard=True):
    """返回每套基准的固定次序。RoboTwin 的实际种子由原生初始化决定。"""
    seeds = settings.run_config("behavior")["seeds"]
    tasks = read("configs/behavior/tasks.json")
    single = read("configs/libero/tasks.json")["cases"]
    twin = {**read("configs/robotwin/run.json"), **read("configs/robotwin/tasks.json")}
    dojo = read("configs/robodojo/tasks.json")
    if manifest(dojo) != read("scripts/robodojo/protocol/tasks.json"):
        raise ValueError("RoboDojo 指令或顺序有变")
    if Counter(row["category"] for row in dojo) != {k: v for k, v in COUNTS.items() if k != "Open"}:
        raise ValueError("RoboDojo 类别有变")
    if any(
        len({case[key] for case in single}) != len(single)
        for key in ("id", "backend", "source_group")
    ):
        raise ValueError("LIBERO-PRO 任务重复")
    if any(
        not re.fullmatch(r"(spatial|object|goal|long)-[0-9]{2}-[0-9]{2}", row["id"])
        or row["id"].split("-")[-1] != str(row["seed"]).zfill(2)
        for row in single
    ):
        raise ValueError("LIBERO-PRO 编号与种子不符")
    if not all(re.fullmatch(r"[a-z][a-z0-9_]*", task) for task in twin["tasks"]):
        raise ValueError("无效的 RoboTwin 任务名")
    suites = {
        "libero": [(case["id"], case["seed"]) for case in single],
        "robotwin": [(task, twin["start_seed"]) for task in twin["tasks"]],
        "robodojo": [(row["task"], row["seed"]) for row in dojo],
        "behavior": [(task, seed) for seed in seeds for task in tasks],
    }
    result = {}
    for name, entries in suites.items():
        if standard and len(entries) != SIZES[name]:
            raise ValueError(f"{name} 标准清单应有 {SIZES[name]} 题。自定义清单请用 --custom")
        if not entries or len(set(entries)) != len(entries):
            raise ValueError(f"{name} 数量或初态重复")
        if any(type(seed) is not int or seed < 0 for _, seed in entries):
            raise ValueError(f"{name} 种子无效")
        result[name] = [
            dict(number=i, task=task, seed=seed) for i, (task, seed) in enumerate(entries, 1)
        ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", nargs="?", choices=SIZES)
    parser.add_argument("--json", action="store_true", help="输出可冻结的完整清单")
    parser.add_argument("--custom", action="store_true", help="查看自定义数量的开发清单")
    args = parser.parse_args()
    suites = inventory(standard=not args.custom)
    if args.suite:
        suites = {args.suite: suites[args.suite]}
    if args.json:
        print(json.dumps(suites, indent=2))
        return
    for suite, rows in suites.items():
        print(f"{suite}  {len(rows)}")
        if args.suite:
            for row in rows:
                print(f"{row['number']:02}  {row['task']}  seed={row['seed']}")


if __name__ == "__main__":
    main()
