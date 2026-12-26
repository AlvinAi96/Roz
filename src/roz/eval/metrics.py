"""多路批次按时间区间并集计算吞吐，同一时段只计一次，续跑间的停机时间单列。"""

from collections import defaultdict


def execution_windows(results):
    """统计用例进程区间。对缺少开始时间的历史回执不推算吞吐。"""
    rows = [row for row in results if row["execution_status"] != "not_run"]
    if not rows or any("started_at" not in row for row in rows):
        return None
    periods = sorted((r["started_at"], r["started_at"] + r["wall_s"]) for r in rows)
    first = end = periods[0][0]
    duration = 0.0
    for start, stop in periods:
        duration += max(0.0, stop - max(end, start))
        end = max(end, stop)
    completed = sum(r["execution_status"] == "completed" for r in rows)
    return dict(
        active_s=duration,
        gap_s=max(0.0, end - first - duration),
        completed=completed,
        completed_per_hour=3600 * completed / duration if duration > 0 else None,
        scope="仅统计已启动用例的时间并集，含初始化和策略等待，未计入用例之间的调度间隔",
    )


def families(plan, results):
    """按套件保留计划数、有效终局、未完成和异常，避免把有效用例成功率当作全计划成功率。"""
    from roz.envs.registry import task_profile

    groups = defaultdict(list)
    for row in results:
        backend = row["case"]["backend"]
        profile = (
            plan.get("scenarios", {}).get(row["case"]["id"], {}).get("profile")
            or task_profile(backend)
            or {}
        )
        suite = profile.get("benchmark") or profile.get("task", backend).split("/")[0]
        groups[suite].append(row)
    report = {}
    for suite, rows in groups.items():
        valid = [x for x in rows if x.get("eligible") and x["task_status"] in ("PASS", "FAIL")]
        success = sum(x["task_status"] == "PASS" for x in valid)
        errors = sum(
            x["execution_status"] not in ("completed", "not_run", "interrupted") for x in rows
        )
        pending = sum(x["execution_status"] in ("not_run", "interrupted") for x in rows)
        report[suite] = dict(
            planned=len(rows),
            valid=len(valid),
            success=success,
            errors=errors,
            unfinished=pending,
            unverified=len(rows) - len(valid) - pending - errors,
            valid_success_rate=success / len(valid) if valid else None,
        )
    return report
