"""按事先指定的九题更新范围检查公开数据，可选核对当地封存批次。"""

import argparse
import json
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())


def index(filename):
    rows = load(HERE / filename)
    by_id = {r["id"]: r for r in rows}
    if len(rows) != 40 or len(by_id) != 40:
        raise ValueError(f"{filename} 需要 40 条不同任务记录")
    return by_id


def report(label, rows, usage):
    times = [r["wall_s"] for r in rows]
    passed = sum(r["native"] == "PASS" for r in rows)
    tokens = mean(usage[r["id"]]["total_tokens"] for r in rows)
    print(f"{label} {passed}/{len(rows)}  平均 {mean(times):.2f}s  中位 {median(times):.2f}s  平均 {tokens:,.0f} Token")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, help="可选的感知修订封存计划路径")
    args = parser.parse_args()
    old, latest = index("results.json"), index("history-c2.json")
    tasks = load(HERE / "tasks.json")
    if len(tasks) != 40 or set(old) != set(latest) or set(old) != {t["case"]["id"] for t in tasks}:
        raise ValueError("任务清单不一致")
    cases = [
        t["case"] for t in tasks
        if (t["batch"] == 1 and t["case"]["id"] != "long-06-35")
        or t["case"]["id"] in {"object-03-19", "object-00-49"}
    ]
    ids = [c["id"] for c in cases]
    if len(ids) != 9 or set(ids) != {k for k in old if old[k] != latest[k]}:
        raise ValueError("重测范围有误")
    for k, row in latest.items():
        if row["native"] not in {"PASS", "FAIL"} or not 0 < row["wall_s"] < float("inf"):
            raise ValueError(k)
        if (k in ids) != (row["version"] == "C2"):
            raise ValueError(k)
    if args.plan:
        import hashlib
        from roz.eval.evidence import verify_results
        from roz.eval.report import aggregate

        cfg = load(HERE / "config.json")
        plan, rows = verify_results(args.plan)
        digest = hashlib.sha256(json.dumps(plan["fingerprint"]["runtime"], sort_keys=True).encode())
        if (
            plan["cases"] != cases or len(rows) != len(cases)
            or digest.hexdigest() != cfg["versions"]["C2"]["runtime_sha256"]
            or plan["information_access"] != cfg["information_access"]
            or plan["experience"]["cases"] or plan["learned_policies"] or plan.get("frozen_skills")
            or aggregate(plan, rows)["protocol_status"] != "PASS"
        ):
            raise ValueError("复测计划、版本或协议异常")
        for row in rows:
            k = row["case"]["id"]
            root = args.plan.parent / "cases" / k
            grade = load(root / "run/private/terminal-grade.json")["check"]["status"]
            if (
                row["execution_status"] != "completed"
                or latest[k]["plan_id"] != plan["plan_id"]
                or latest[k]["result_hash"] != load(root / "seal.json")["result_hash"]
                or latest[k]["wall_s"] != row["wall_s"]
                or latest[k]["programs"] != row["report"]["programs"]
                or latest[k]["actions"] != row["report"]["actions_confirmed"]
                or latest[k]["native"] != row["task_status"] or grade != row["task_status"]
            ):
                raise ValueError(k)
    usage = index("history-tokens.json")
    if set(usage) != set(latest):
        raise ValueError("Token 任务清单不一致")
    for k, u in usage.items():
        if (
            u["result_hash"] != latest[k]["result_hash"]
            or u["total_tokens"] != u["input_tokens"] + u["output_tokens"]
            or not 0 <= u["cached_input_tokens"] <= u["input_tokens"]
            or u["output_tokens"] < 0
        ):
            raise ValueError(k)
    for suite in ("Spatial", "Object", "Goal", "Long"):
        rows = [r for k, r in latest.items() if k.startswith(suite.lower() + "-")]
        if len(rows) != 10:
            raise ValueError(suite)
        report(suite, rows, usage)
    report("合并成绩", list(latest.values()), usage)


if __name__ == "__main__":
    main()
