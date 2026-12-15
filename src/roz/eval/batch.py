"""调度冻结用例，保留失败和中断，只续跑未启动项。"""

from pathlib import Path

from roz.eval.evidence import verify_results
from roz.eval.plan import verify_plan
from roz.eval.report import aggregate
from roz.records.store import atomic_json


def run(plan_path, *, resume=False, max_cases=None):
    """Explicitly continue unstarted cases; never retry any declared attempt."""
    import fcntl

    if max_cases is not None and (type(max_cases) is not int or max_cases <= 0):
        raise ValueError("max_cases must be a positive integer")
    path = Path(plan_path).resolve()
    with (path.parent / "execution.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("another evaluation driver is active") from None
        return _run_locked(path, resume=resume, max_cases=max_cases)


def _run_locked(plan_path, *, resume=False, max_cases=None):

    plan_path = Path(plan_path).resolve()
    plan = verify_plan(plan_path)
    root = plan_path.parent
    cases_root = root / "cases"
    if cases_root.exists() and not resume:
        raise ValueError(
            "evaluation already started; use report to inspect it, never silently retry cases"
        )
    cases_root.mkdir(exist_ok=True)
    # A directory is a started attempt. Missing receipts must be reviewed/sealed
    # as interrupted, never silently reset and run again.
    for case in plan["cases"]:
        directory = cases_root / case["id"]
        if directory.exists() and not (
            (directory / "result.json").is_file() and (directory / "seal.json").is_file()
        ):
            raise ValueError(
                "unsealed started case requires interruption review; never retry: " + case["id"]
            )
    _, previous = verify_results(plan_path)
    if any(row["execution_status"] == "protocol_error" for row in previous):
        raise ValueError("prior protocol error requires a newly reviewed plan")

    pending = [case for case in plan["cases"] if not (cases_root / case["id"]).exists()]
    if max_cases is not None and len(pending) > max_cases:
        atomic_json(
            root / "execution-state.json",
            {
                "status": "pending",
                "reason": "declared invocation case limit",
                "next_case": pending[max_cases]["id"],
            },
        )
        pending = pending[:max_cases]

    deferred = False

    def admit(case):
        nonlocal deferred
        if deferred:
            return False
        if not plan.get("quota_policy"):
            return True
        from roz.eval.quota import admission

        quota = admission(plan["quota_policy"])
        atomic_json(root / "quota-admission.json", quota)
        if not quota["admit"]:
            deferred = True
            atomic_json(
                root / "execution-state.json",
                {"status": "waiting_for_quota", "next_case": case["id"], "quota": quota},
            )
        return quota["admit"]

    from roz.eval.parallel import dispatch
    from roz.eval.supervision import supervise

    dispatch(plan, pending, lambda case, stop: supervise(plan_path, plan, case, stop), admit)
    verified, results = verify_results(plan_path)
    report = aggregate(verified, results)
    atomic_json(root / "report.json", report)
    if report["executed_cases"] == report["planned_cases"]:
        atomic_json(
            root / "execution-state.json",
            {
                "status": "complete",
                "executed_cases": report["executed_cases"],
                "protocol_status": report["protocol_status"],
            },
        )
    return report


def from_config(config, out=None, *, resume=False, max_cases=None):
    """首次启动冻结配置、程序与依赖。续跑必须指定原目录，并逐字核对原配置。"""
    from uuid import uuid4

    from roz.eval.plan import freeze
    from roz.memory.library import file_hash

    if resume and not out:
        raise ValueError("续跑需要用 --out 指向已有批次")
    root = Path(out or Path("runs") / "batches" / uuid4().hex[:12]).resolve()
    path = root / "plan.json"
    if resume:
        plan = verify_plan(path)
        if plan.get("config_sha256") != file_hash(Path(config)):
            raise ValueError("批次配置已变化，请核对原文件")
    else:
        freeze(config, root)
    report = run(path, resume=resume, max_cases=max_cases)
    return dict(
        plan=str(path),
        report=str(root / "report.json"),
        **{
            k: report[k]
            for k in (
                "planned_cases",
                "executed_cases",
                "qualifying_successes",
                "success_rate",
                "protocol_status",
            )
        },
    )
