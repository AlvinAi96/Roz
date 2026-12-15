"""分别统计启动、终止、原生成功和成本。"""


def aggregate(plan, results):
    from roz.eval.metrics import execution_windows, families

    protocol_ok = all(
        row["execution_status"] not in ("protocol_error", "not_run") for row in results
    )
    successes = sum(row.get("eligible", False) and row["task_status"] == "PASS" for row in results)
    counts = {
        status: sum(row["task_status"] == status for row in results)
        for status in ("PASS", "FAIL", "UNKNOWN", "NOT_CHECKED")
    }
    reports = [row["report"] for row in results if row.get("report") is not None]
    unknown_actions = sum(
        row.get("report") is None or row["report"]["actions_exact"] is None for row in results
    )
    dev_reports = [row["report"] for row in plan["development_ledger"] if row["report"] is not None]
    wall = sum(row["wall_s"] for row in results)
    known_reported_cost = sum(r["model"]["known_cost_usd_sum"] for r in reports)
    reported_complete = len(reports) == len(results) and all(
        r["model"]["reported_cost_usd"] is not None for r in reports
    )
    learned_models = {
        model["sha256"]: model
        for report in reports
        for model in report.get("learned_policy", {}).get("models", [])
    }
    return {
        "schema": 1,
        "task_groups": families(plan, results),
        "throughput": execution_windows(results),
        "plan_id": plan["plan_id"],
        "name": plan["name"],
        "policy_kind": plan["policy"]["kind"],
        "claims": plan["claims"],
        "split": plan["split"],
        "protocol_status": "PASS"
        if protocol_ok
        else "FAIL"
        if any(row["execution_status"] == "protocol_error" for row in results)
        else "NOT_CHECKED",
        "planned_cases": len(plan["cases"]),
        "executed_cases": sum(row["execution_status"] != "not_run" for row in results),
        "qualifying_successes": successes,
        "task_verdict_counts": counts,
        "success_rate": successes / len(plan["cases"]) if protocol_ok else None,
        "evaluation": {
            "wall_s": wall,
            "vla_requests": sum(r.get("vla", {}).get("requests", 0) for r in reports),
            "vla_request_s": sum(r.get("vla", {}).get("request_s", 0) for r in reports),
            "actions_debited_known_sum": sum(r["actions_debited"] for r in reports),
            "actions_confirmed_known_sum": sum(r["actions_confirmed"] for r in reports),
            "unknown_action_cases": unknown_actions,
            "programs_known_sum": sum(r["programs"] for r in reports),
            "local_policy_inferences_known_sum": sum(
                r.get("learned_policy", {}).get("inferences", 0) for r in reports
            ),
            "local_policy_inference_s_known_sum": sum(
                r.get("learned_policy", {}).get("inference_s", 0.0) for r in reports
            ),
            "local_policy_compute_cost_usd": None,
            "unique_learned_models": len(learned_models),
            "declared_training_wall_s_unique_models": (
                sum(m["training"]["wall_s"] for m in learned_models.values())
                if all(m["training"].get("wall_s") is not None for m in learned_models.values())
                else None
            ),
            "reported_model_cost_usd_known_sum": known_reported_cost,
            "reported_model_cost_complete": reported_complete,
            "reported_model_cost_usd_per_success": known_reported_cost / successes
            if successes and reported_complete and protocol_ok
            else None,
            "wall_s_per_success": wall / successes if successes and protocol_ok else None,
        },
        "development_observed": {
            "records": len(plan["development_ledger"]),
            "reportable_records": len(dev_reports),
            "actions_debited_known_sum": sum(r["actions_debited"] for r in dev_reports),
            "wall_s_lower_bound": sum(r["wall_s"] for r in dev_reports),
            "scope": "frozen declared run records only; excludes unrecorded engineering/model work",
        },
        "development_plus_evaluation_wall_s_lower_bound_per_success": (
            wall + sum(r["wall_s"] for r in dev_reports)
        )
        / successes
        if successes and protocol_ok
        else None,
        "cases": results,
    }


def format_summary(report):
    """用已核对的汇总展示每项成绩的分母，并保留逐例执行状态。"""
    planned = report["planned_cases"]
    counts = report["task_verdict_counts"]
    judged = counts["PASS"] + counts["FAIL"]
    native = (
        f"{counts['PASS']}/{judged}（{counts['PASS'] / judged:.1%}）"
        if judged
        else "暂无 PASS 或 FAIL"
    )
    rate = report["success_rate"]
    if rate is None:
        reason = "协议校验失败" if report["protocol_status"] == "FAIL" else "封存未齐"
        overall = f"暂不可用（{reason}）"
    else:
        overall = f"{report['qualifying_successes']}/{planned}（{rate:.1%}）"
    lines = [
        f"评测 {report['name']}",
        f"封存覆盖 {report['executed_cases']}/{planned}",
        f"原生通过（已判定）{native}",
        f"全计划成功率 {overall}",
        "",
        "用例\t执行状态\t原生终局\t计入成功",
    ]
    for row in report["cases"]:
        credited = row.get("eligible", False) and row["task_status"] == "PASS"
        lines.append(
            f"{row['case']['id']}\t{row['execution_status']}\t{row['task_status']}\t"
            + ("是" if credited else "否")
        )
    return "\n".join(lines)
