"""只读核对 Roz C 运行源码和 40 题合并记录。不会启动模型、执行程序或加载仿真。"""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from check_history import HERE, index, load
from roz.eval.evidence import verify_results
from roz.records.provenance import provenance


def fingerprint(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_case(row, case_dir, entry, usage):
    """只在宿主封存校验通过后读分段程序与模型用量。"""
    k = entry["id"]
    run = case_dir / "run"
    require(
        row["execution_status"] == "completed"
        and row["plan_id"] == entry["plan_id"]
        and load(case_dir / "seal.json")["result_hash"] == entry["result_hash"] == usage["result_hash"]
        and row["task_status"] == entry["native"] == load(run / "private/terminal-grade.json")["check"]["status"]
        and row["wall_s"] == entry["wall_s"]
        and row["report"]["actions_confirmed"] == entry["actions"]
        and row["report"]["programs"] == entry["programs"],
        f"{k} 结果与封存不一致",
    )
    segments = run / "artifacts/segments"
    programs = sorted(segments.glob("*/program.py"))
    require(len(programs) == entry["programs"], f"{k} 程序段数不符")
    for program in programs:
        request = load(program.parent / "request.json")
        require(program.read_text() == request["code"], f"{k} 程序与请求不符 {program.parent.name}")
        load(program.parent / "result.json")
    calls = list((run / "artifacts/model_calls").glob("*.json"))
    require(len(calls) == 1, f"{k} 缺失或重复的模型回执")
    receipt = load(calls[0])["usage"]
    for key in ("input_tokens", "output_tokens", "cached_input_tokens"):
        require(usage[key] == receipt[key], f"{k} {key} 不符")
    require(usage["total_tokens"] == receipt["input_tokens"] + receipt["output_tokens"], f"{k} 总量不符")
    return len(programs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plans", nargs="*", type=Path, help="合并成绩引用的全部原始 plan.json")
    args = parser.parse_args()
    config = load(HERE / "config.json")
    versions = config["versions"]
    digest = fingerprint(provenance())
    require(digest == versions["C2"]["runtime_sha256"], "运行源码或操作 Skill 与感知修订不一致")
    print("Roz C 运行指纹一致", digest)
    if not args.plans:
        print("未提供原始计划，仅核对运行指纹")
        return
    latest, tokens = index("history-c2.json"), index("history-tokens.json")
    cases = {x["case"]["id"]: x["case"] for x in load(HERE / "tasks.json")}
    require(set(cases) == set(latest) == set(tokens), "任务集不一致")
    pending = defaultdict(set)
    for k, entry in latest.items():
        pending[entry["plan_id"]].add(k)
    count = segments = 0
    for path in args.plans:
        plan, rows = verify_results(path)
        keys = pending.pop(plan["plan_id"], None)
        require(keys, f"未引用或重复的计划 {path}")
        manifest = fingerprint(plan["fingerprint"]["runtime"])
        by_id = {row["case"]["id"]: row for row in rows}
        require(len(rows) == len(by_id), f"计划内任务重复 {path}")
        for k in sorted(keys):
            version = versions[latest[k]["version"]]
            require(
                manifest == version["runtime_sha256"]
                and plan["information_access"] == config["information_access"]
                and not plan["experience"]["cases"]
                and not plan["learned_policies"] and not plan.get("frozen_skills")
                and all(plan["limits"][name] == value for name, value in version["limits"].items())
                and k in by_id and by_id[k]["case"] == cases[k],
                f"{k} 版本、权限、预算或初态不符",
            )
            segments += verify_case(by_id[k], path.parent / "cases" / k, latest[k], tokens[k])
            count += 1
    require(not pending, f"仍缺少计划 {sorted(pending)}")
    print(f"已核对 {count} 题，{segments} 段程序，{len(args.plans)} 份计划")


if __name__ == "__main__":
    main()
