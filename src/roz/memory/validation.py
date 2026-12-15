"""从两份已冻结的评测中核对候选技能的入库门槛。"""

import math
from pathlib import Path

from roz.eval.evidence import verify_results
from roz.memory.library import ExperienceStore, file_hash
from roz.records.database import terminal_status
from roz.records.store import read_events


def admission_spec(value):
    """在冻结用例时确定门槛，防止按已看到的结果重新设置。"""
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"min_rate", "min_gain", "max_actions"}:
        raise ValueError("入库门槛须包含 min_rate、min_gain 和 max_actions")
    min_rate, min_gain, max_actions = (
        value[key] for key in ("min_rate", "min_gain", "max_actions")
    )
    if any(
        type(n) not in (int, float) or not math.isfinite(n) or not 0 <= n <= 1
        for n in (min_rate, min_gain)
    ):
        raise ValueError("成功率和改善门槛需要 0 到 1 的数")
    if type(max_actions) is not int or max_actions < 1:
        raise ValueError("动作门槛需要正整数")
    return value


def inspected(path, *, historical=False):
    """复核清单、运行版本、证据封存，以及每例私有原生评分。"""
    from roz.eval.plan import verify_plan

    current = None if historical else verify_plan(path)
    plan, rows = verify_results(path)
    if current is not None and current["plan_id"] != plan["plan_id"]:
        raise ValueError("验证期间评测清单发生变化")
    if plan["information_access"]["privileged"] or plan["information_access"]["trusted_code"]:
        raise ValueError("入库验证仅允许非特权、受限执行")
    if not plan["development_ledger"]:
        raise ValueError("清单需要列明实际开发记录")
    results = []
    for row in rows:
        case_dir = path.parent / "cases" / row["case"]["id"]
        if (
            row["execution_status"] != "completed"
            or row["task_status"] not in ("PASS", "FAIL")
            or not row.get("eligible")
            or (row.get("report") or {}).get("actions_exact") is None
        ):
            raise ValueError("入库验证存在未结束、异常或未获得原生判定的用例")
        if terminal_status(case_dir / "run") != row["task_status"]:
            raise ValueError("评分与用例结果不一致")
        results.append(
            dict(
                case=row["case"]["id"],
                task_status=row["task_status"],
                actions=row["report"]["actions_exact"],
                seal_sha256=file_hash(case_dir / "seal.json"),
            )
        )
    return plan, results


def variants(baseline, candidate_path, candidate, experience_id):
    """确认对照只改变候选脚本或单条文本经验，返回待登记的内容。"""
    left, right = (p["policy"] for p in (baseline, candidate))
    if any(
        left[key] != right[key]
        for key in ("kind", "model_usage", "model_versions", "codex_launcher")
    ):
        raise ValueError("两批必须使用同一种策略与相同模型")
    if right["kind"] == "restricted_program":
        if experience_id is not None or candidate["information_access"]["task_prior"]:
            raise ValueError("脚本对照须关闭经验检索")
        if len(left["files"]) != 1 or len(right["files"]) != 1:
            raise ValueError("受限脚本只允许单文件")
        if left["files"][left["entry"]] == right["files"][right["entry"]]:
            raise ValueError("基线和候选脚本相同")
        return dict(kind="program", file=right["entry"], sha256=right["files"][right["entry"]])

    if (
        right["kind"] != "external_coding_agent"
        or left != right
        or not candidate["information_access"]["task_prior"]
    ):
        raise ValueError("文字经验对照需要同版 Agent、相同策略和显式经验开关")
    added = candidate["experience"]["cases"]
    existing = baseline["experience"]["cases"]
    if (
        experience_id not in added
        or {k: v for k, v in added.items() if k != experience_id} != existing
    ):
        raise ValueError("候选批次应只新增指定的一条经验")
    library = ExperienceStore(
        candidate_path.parent / candidate["experience"]["path"], readonly=True
    )
    doc = library.get(experience_id)
    for case in candidate["cases"]:
        events, torn = read_events(
            candidate_path.parent / "cases" / case["id"] / "run/events.jsonl"
        )
        if torn or not any(
            e["kind"] == "experience_retrieved"
            and any(item["id"] == experience_id for item in e["result"]["matches"])
            for e in events
        ):
            raise ValueError("缺少候选经验实际检索的用例证据")
    return dict(kind="text", evidence_id=experience_id, experience=doc)


def compare(baseline_path, candidate_path, *, experience_id=None, historical=False):
    """同一组留出初态逐例对照。缺例、换条件、越过动作门槛都无法入库。"""
    baseline_path, candidate_path = map(Path, (baseline_path, candidate_path))
    base, before = inspected(baseline_path, historical=historical)
    proposed, after = inspected(candidate_path, historical=historical)
    thresholds = admission_spec(proposed.get("skill_admission"))
    if thresholds is None or thresholds != base.get("skill_admission"):
        raise ValueError("两批须在运行前冻结相同的入库门槛")
    min_rate, min_gain, max_actions = (
        thresholds[key] for key in ("min_rate", "min_gain", "max_actions")
    )
    settings = (
        "cases",
        "scenarios",
        "limits",
        "information_access",
        "depth_noise",
        "deployment",
        "quota_policy",
        "fingerprint",
        "development_roots",
        "development_evaluations",
        "development_ledger",
        "learned_policies",
        "frozen_skills",
    )
    if any(base.get(key) != proposed.get(key) for key in settings):
        raise ValueError("两批须共享初态、开发隔离、预算、模型服务及运行版本")
    variant = variants(base, candidate_path, proposed, experience_id)
    count = len(after)
    before_passed = sum(row["task_status"] == "PASS" for row in before)
    passed = sum(row["task_status"] == "PASS" for row in after)
    after_max = max(row["actions"] for row in after)
    gain = (passed - before_passed) / count
    qualifies = passed / count >= min_rate and gain >= min_gain and after_max <= max_actions
    report = dict(
        status="PASS" if qualifies else "FAIL",
        baseline_plan=base["plan_id"],
        candidate_plan=proposed["plan_id"],
        baseline=before,
        candidate=after,
        planned_cases=count,
        baseline_successes=before_passed,
        candidate_successes=passed,
        gain=gain,
        max_actions_observed=after_max,
        limits=dict(min_rate=min_rate, min_gain=min_gain, max_actions=max_actions),
    )
    return report, variant
