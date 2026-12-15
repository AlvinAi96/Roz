"""技能候选的声明、验证和登记入口。"""

from pathlib import Path

from roz.memory.skills import SkillLibrary
from roz.memory.validation import compare
from roz.runtime.config import load_yaml, mapping


def admit(config):
    """只从已有封存批次评审。门槛由批次清单冻结。"""
    path = Path(config).resolve()
    spec = mapping(
        load_yaml(path),
        {
            "name",
            "version",
            "summary",
            "conditions",
            "baseline",
            "candidate",
            "experience_id",
            "library",
        },
        "技能候选",
    )
    required = {"name", "version", "summary", "conditions", "baseline", "candidate", "library"}
    if required - spec.keys():
        raise ValueError("候选配置缺少 " + "、".join(sorted(required - spec.keys())))
    for key in ("baseline", "candidate", "library"):
        if not isinstance(spec[key], str) or not spec[key].strip():
            raise ValueError(f"{key} 需要路径")
    baseline, candidate, library = (
        path.parent / spec[key] for key in ("baseline", "candidate", "library")
    )
    report, variant = compare(baseline, candidate, experience_id=spec.get("experience_id"))
    entry = None
    if report["status"] == "PASS":
        entry = SkillLibrary(library).register(
            spec["name"],
            spec["version"],
            spec["summary"],
            spec["conditions"],
            report,
            variant,
            candidate,
        )
    return {"validation": report, "registered": entry}
