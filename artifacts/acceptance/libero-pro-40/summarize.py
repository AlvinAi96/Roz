"""独立重算完整 40 题的原生通过率，缺失、错版或协议异常时停止。"""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, median

from roz.eval.evidence import verify_results
from roz.eval.report import aggregate

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--uniform", action="store_true")
    args = parser.parse_args()
    config = load(HERE / "config.json")
    tasks = load(HERE / "tasks.json")
    groups = (["1C"] if args.uniform else ["1A", "1B"]) + list("2345")
    results = {}
    threads = set()
    # 可选目录只允许替换模型服务在首个工具调用之前中断的题。
    recovery = args.output / "recovery/batch"
    missing = []
    if (recovery / "plan.json").is_file():
        groups.append("recovery")
    for group in groups:
        version = "C" if group == "recovery" else (group[1:] or "C")
        root = args.output / group / "batch"
        plan, rows = verify_results(root / "plan.json")
        runtime = config["versions"][version]
        digest = hashlib.sha256(
            json.dumps(plan["fingerprint"]["runtime"], sort_keys=True).encode()
        ).hexdigest()
        expected = (
            missing
            if group == "recovery"
            else [
                r["case"]
                for r in tasks
                if r["batch"] == int(group[0]) and (args.uniform or r["version"] == version)
            ]
        )
        # 原始 A 批还包括后来改用 B 版复测的三题。只按固定清单替换，不看成绩。
        original = [r["case"] for r in tasks if r["batch"] == 1]
        allowed = [expected, original] if group == "1A" else [expected]
        if (
            plan["cases"] not in allowed
            or digest != runtime["runtime_sha256"]
            or any(plan["limits"][k] != v for k, v in runtime["limits"].items())
            or plan["information_access"] != config["information_access"]
            or plan["experience"]["cases"]
            or plan["learned_policies"]
            or plan.get("frozen_skills")
            or aggregate(plan, rows)["protocol_status"] != "PASS"
        ):
            raise ValueError(f"请检查 {group} 的计划和协议状态")
        for row in rows:
            if row["case"] not in expected:
                continue
            case = row["case"]["id"]
            if (
                group != "recovery"
                and version == "C"
                and row["execution_status"] == "policy_error"
                and row["report"]["programs"] == row["report"]["actions_confirmed"] == 0
            ):
                before = load(root / "cases" / case / "run/private/codex-policy-result.json")
                if (
                    before["provider_error"]
                    and not before["tool_transcript"]
                    and not before["protocol_violation"]
                ):
                    missing.append(row["case"])
                    print(case, "模型服务中断，需独立完整复测")
                    continue
            if (
                case in results
                or row["execution_status"] != "completed"
                or not row["eligible"]
                or row["task_status"] not in ("PASS", "FAIL")
            ):
                raise ValueError(f"结果重复、无效或不完整 {case}")
            private = root / "cases" / case / "run/private"
            policy = load(private / "codex-policy-result.json")
            if (
                not policy["thread_id"]
                or policy["thread_id"] in threads
                or not policy["isolation"]["fresh_profile"]
                or not policy["isolation"]["fresh_ephemeral_thread"]
                or policy["protocol_violation"]
                or policy["inherited_model_config"] != config["policy"]["codex_model_config"]
                or load(private / "terminal-grade.json")["check"]["status"] != row["task_status"]
            ):
                raise ValueError(f"请复核会话与原生评分 {case}")
            threads.add(policy["thread_id"])
            results[case] = row
            print(case, row["task_status"], f"{row['wall_s']:.2f}s")
    if len({r["case"]["backend"] for r in results.values()}) != 40:
        raise ValueError("未覆盖 40 个不同任务")
    times = [r["wall_s"] for r in results.values()]
    passed = sum(r["task_status"] == "PASS" for r in results.values())
    print(f"{passed}/40 ({passed / 40:.1%})  平均 {mean(times):.2f}s  中位 {median(times):.2f}s")


if __name__ == "__main__":
    main()
