"""从官方网页静态资源锁定任务顺序。只解析数据，不执行网页脚本。"""

from collections import Counter
import hashlib
import json
import re
import sys
from pathlib import Path

COUNTS = {"Generalization": 12, "Precision": 8, "Long-Horizon": 8, "Memory": 6, "Open": 8}


def catalog(source):
    """类别或数量变化时停止，避免在不同清单上混跑。"""
    data = source.split("const tr=", 1)[-1].split("]}];", 1)[0] + "]}]"
    groups = json.loads(
        re.sub(r"([{,])(category|name|description|tasks|scoring):", r'\1"\2":', data)
    )
    if [(g["category"], len(g["tasks"])) for g in groups] != list(COUNTS.items()):
        raise ValueError("官方任务分组变化")
    rows = []
    for group in groups[:-1]:
        for item in group["tasks"]:
            name, goal = item["name"], item["description"]
            if not re.fullmatch(r"[a-zA-Z_0-9]+", name) or not goal.strip():
                raise ValueError("无效任务名或指令")
            rows.append(
                dict(
                    task=name,
                    category=group["category"],
                    seed=0,
                    episodes=1,
                    batch=len(rows) // 10 + 1,
                    description=goal,
                )
            )
    if len({row["task"] for row in rows}) != 34:
        raise ValueError("重复任务")
    return rows


def manifest(rows):
    """从指令全文计算摘要，核对冻结清单。"""
    return [
        dict(
            {k: v for k, v in row.items() if k != "description"},
            sha256=hashlib.sha256(row["description"].encode()).hexdigest(),
        )
        for row in rows
    ]


COUNT = 34


def cases(tasks, run, read):
    if manifest(tasks) != read("scripts/robodojo/protocol/tasks.json"):
        raise ValueError("RoboDojo 指令或顺序有变")
    if Counter(row["category"] for row in tasks) != {
        k: v for k, v in COUNTS.items() if k != "Open"
    }:
        raise ValueError("RoboDojo 类别有变")
    return [(row["task"], row["seed"]) for row in tasks]


def verified_catalog(source):
    """核对完整清单及顺序，运行时的任务选择由调度器负责。"""
    rows = catalog(source)
    if manifest(rows) != json.loads((Path(__file__).parent / "protocol/tasks.json").read_text()):
        raise ValueError("任务清单或指令已变化")
    return rows


if __name__ == "__main__":
    print(json.dumps(verified_catalog(Path(sys.argv[1]).read_text()), indent=2))
