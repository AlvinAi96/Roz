"""冻结两题、种子和判分。未知或缺失的回合不能当成有效成绩。"""

import hashlib
import json
from pathlib import Path

TASKS = {
    "picking_up_trash": ("pick up the blue can of soda", 18, 22),
    "turning_on_radio": ("pick up the red radio", 14, 22),
}
SEEDS = range(1, 26)
MODEL = {"model": "gpt-6.3-astra", "model_reasoning_effort": "medium"}
STEPS = 6000
HARNESS = "fa00f0ef2bc1d91d594b9aa502c22133c9f538f7"
BEHAVIOR = "cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def"
ASSETS = {
    "2026-challenge-task-instances": "d4ac3d72dd585178e85d542f28d1b48233b886c80e196e2f9d3aa5993ba21f81",
    "omnigibson-robot-assets": "3d813b2181e0581cf2300a40892de70f8475fe59346ceeea4fb9bf7ff21ce126",
    "behavior-1k-assets": "09e9fce600f841dc611aa96c0b1b9f9074f56f0e67898b37b39bd00c38a0095e",
}
ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text())


def plan():
    """交错两个任务，保证每轮种子一致。"""
    sources = [
        *sorted(Path(__file__).parent.glob("*.py")),
        ROOT / "src/roz/agent/provider.py",
        *sorted((ROOT / "src/roz/runtime/policy").glob("*.py")),
        ROOT / "src/roz/runtime/restricted.py",
        ROOT / "src/roz/runtime/worker.py",
        *sorted((ROOT / "src/roz/checks").rglob("*.py")),
        *sorted((ROOT / "src/roz/benchmarks/behavior/checks").rglob("*.py")),
        ROOT / "src/roz/agent/skill.py",
        ROOT / ".agents/skills/robot-use/SKILL.md",
        ROOT / "src/roz/benchmarks/__init__.py",
        ROOT / "src/roz/benchmarks/behavior/__init__.py",
        ROOT / "src/roz/benchmarks/behavior/adapter.py",
        ROOT / "src/roz/benchmarks/behavior/profile.json",
        ROOT / "src/roz/benchmarks/behavior/SKILL.md",
        ROOT / "src/roz/hardware_fk.py",
        ROOT / "scripts/astra_cost.py",
    ]
    from roz.runtime.policy import mode
    return dict(
        policy_mode=mode(),
        assets=ASSETS,
        model=MODEL,
        steps=STEPS,
        harness=HARNESS,
        behavior=BEHAVIOR,
        source={str(p.relative_to(ROOT)): sha(p) for p in sources},
        cases=[dict(task=t, seed=s) for s in SEEDS for t in TASKS],
    )


def verify(folder, case, fingerprint):
    row = read(folder / "result.json")
    if (
        row["case"] != case
        or row["plan"] != fingerprint
        or row["status"] != "completed"
        or row["model"] != MODEL
        or not 0 < row["steps"] <= STEPS
    ):
        raise ValueError(f"回合不匹配 {folder}")
    for name in [
        "reset.json",
        "policy.json",
        "witness.json",
        "rollout.mp4",
        "commands.jsonl",
        "steps.jsonl",
    ]:
        if sha(folder / name) != row["files"][name]:
            raise ValueError(f"文件摘要不符 {folder / name}")
    policy = read(folder / "policy.json")
    reset = read(folder / "reset.json")
    if (
        policy["status"] != "completed"
        or policy["model"] != MODEL["model"]
        or policy["reasoning_effort"] != MODEL["model_reasoning_effort"]
        or policy["protocol_violation"]
        or policy["error"]
        or reset["instance_id"] != case["seed"]
        or reset["activity_name"] != case["task"]
    ):
        raise ValueError("策略或任务不匹配")
    with (folder / "steps.jsonl").open() as stream:
        if [json.loads(line)["step"] for line in stream] != list(range(1, row["steps"] + 1)):
            raise ValueError("缺失控制步骤")
    evidence = read(folder / "witness.json")
    if (
        evidence["steps_observed"] != row["steps"]
        or evidence["task_name"] != case["task"]
        or evidence["rule"]["lift_threshold_m"] != 0.005
        or evidence["protocol_success"] is not row["success"]
        or evidence["checks"]["held_and_lifted"] is not row["success"]
        or (evidence["success_step"] is not None) != row["success"]
    ):
        raise ValueError(f"抓取证据不一致 {folder}")
    return row


def compare(rows):
    """按完整任务报告差值。开发种子、重复种子和未判定项不得并入。"""
    seen = set()
    for r in rows:
        key = (r["case"]["task"], r["case"]["seed"])
        if (
            key[0] not in TASKS
            or key[1] not in SEEDS
            or key in seen
            or type(r["success"]) is not bool
            or r["status"] != "completed"
        ):
            raise ValueError(key)
        seen.add(key)
    result = {}
    for t, (_, cap, aspire) in TASKS.items():
        part = [r for r in rows if r["case"]["task"] == t]
        n = len(part)
        wins = sum(r["success"] for r in part)
        result[t] = dict(
            completed=n,
            wins=wins,
            roz_pct=4 * wins if n == 25 else None,
            cap_agent0_pct=4 * cap,
            aspire_pct=4 * aspire,
            delta_cap_pp=4 * (wins - cap) if n == 25 else None,
            delta_aspire_pp=4 * (wins - aspire) if n == 25 else None,
        )
    if len(rows) == 50:
        pct = 2 * sum(r["success"] for r in rows)
        result["overall"] = dict(
            roz_pct=pct,
            cap_agent0_pct=64,
            aspire_pct=88,
            delta_cap_pp=pct - 64,
            delta_aspire_pp=pct - 88,
        )
    return result
