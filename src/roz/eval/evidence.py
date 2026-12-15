"""核对计划摘要、用例封存及文件完整性，缺失结果保留未运行状态。"""

import json
from pathlib import Path

from roz.memory.library import file_hash
from roz.records.store import digest


def load_plan(path):
    plan = json.loads(Path(path).read_text())
    content = {key: value for key, value in plan.items() if key != "plan_id"}
    if plan.get("plan_id") != digest(content):
        raise ValueError("sealed plan checksum mismatch")
    return plan


def artifact_index(root):
    if any(path.is_symlink() for path in Path(root).rglob("*")):
        raise ValueError("trial evidence cannot contain symlinks")
    return {
        str(path.relative_to(root)): file_hash(path)
        for path in sorted(Path(root).rglob("*"))
        if path.is_file()
        and str(path.relative_to(root)) not in ("run/host.json", "seal.json", "result.json")
    }


def verify_results(plan_path):
    plan = load_plan(plan_path)
    root = Path(plan_path).resolve().parent
    results = []
    for case in plan["cases"]:
        directory = root / "cases" / case["id"]
        if not (directory / "result.json").exists():
            results.append(
                {
                    "case": case,
                    "execution_status": "not_run",
                    "task_status": "NOT_CHECKED",
                    "report": None,
                    "wall_s": 0.0,
                    "eligible": False,
                }
            )
            continue
        result = json.loads((directory / "result.json").read_text())
        seal = json.loads((directory / "seal.json").read_text())
        if (
            result.get("case") != case
            or result.get("plan_id") != plan["plan_id"]
            or digest(result) != seal["result_hash"]
            or artifact_index(directory) != seal["artifacts"]
        ):
            raise ValueError("trial result or artifact integrity failed: " + case["id"])
        results.append(result)
    return plan, results
