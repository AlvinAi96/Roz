"""验证登记证据并将操作者选定的技能版本冻结到批次目录。"""

import json
import shutil
from pathlib import Path

from roz.eval.evidence import load_plan
from roz.memory.library import file_hash
from roz.memory.skills import SkillLibrary
from roz.memory.validation import compare


def prepare(base, spec, access, consumed, ledger):
    """只接收明确列出的版本，并复用评测已经声明的开发和验证来源。"""
    library = spec.get("skill_library")
    versions = spec.get("skill_versions")
    if library is None and versions is None:
        return None
    if not access.task_prior or access.privileged or access.trusted_code:
        raise ValueError("冻结技能需要显式启用任务先验，并使用普通传感器权限和受限程序")
    if (
        not isinstance(library, str)
        or not library.strip()
        or not isinstance(versions, list)
        or not versions
        or not all(isinstance(version, str) for version in versions)
        or len(set(versions)) != len(versions)
    ):
        raise ValueError("skill_library 和不重复的 skill_versions 需要同时声明")
    source = SkillLibrary(base / library)
    plans = {}
    for path in consumed:
        plan = load_plan(path)
        plans[plan["plan_id"]] = (path, plan)
    scene_groups = {(row["scene_key"], row["source_group"]) for row in ledger}
    entries = {}
    for identifier in sorted(versions):
        directory = source.version_directory(identifier)
        manifest = source.read(directory)
        if identifier != manifest["id"]:
            raise ValueError("所选技能标识与登记目录不一致")
        report = json.loads((directory / "validation.json").read_text())
        references = {}
        for arm in ("baseline", "candidate"):
            plan_id = report[arm + "_plan"]
            if plan_id not in plans:
                raise ValueError("技能入库对照须加入 development_evaluations")
            path, prior = plans[plan_id]
            if any(
                (row["scene_key"], row["source_group"]) not in scene_groups
                for row in prior["development_ledger"]
            ):
                raise ValueError("当前评测缺少技能的原开发来源，请声明后再冻结")
            references[arm] = {
                "path": str(path),
                "plan_id": plan_id,
                "seals": {row["case"]: row["seal_sha256"] for row in report[arm]},
            }

        text = (
            json.loads((directory / "experience.json").read_text())
            if manifest["kind"] == "text"
            else None
        )
        checked, variant = compare(
            references["baseline"]["path"],
            references["candidate"]["path"],
            experience_id=text["id"] if text is not None else None,
            historical=True,
        )
        if checked != report or variant["kind"] != manifest["kind"]:
            raise ValueError("登记报告与入库评测证据不符")
        if text is not None:
            if variant["experience"] != text:
                raise ValueError("登记文字经验与入库版本不符")
        elif variant["sha256"] != manifest["files"]["program.py"]:
            raise ValueError("登记程序与入库版本不符")
        entries[identifier] = {
            "sha256": manifest["sha256"],
            "admission": references,
        }
    return source, entries


def write_snapshot(output, selection):
    """只复制清单登记文件，原技能库的后续变更不会进入批次。"""
    source, entries = selection
    snapshot = {"path": "frozen_skills", "entries": entries}
    frozen = SkillLibrary(output / snapshot["path"], version_hashes(snapshot))
    for identifier in entries:
        old = source.version_directory(identifier)
        manifest = source.read(old)
        directory = frozen.version_directory(identifier)
        directory.mkdir(parents=True)
        for name in (*manifest["files"], "manifest.json"):
            shutil.copyfile(old / name, directory / name)
        frozen.read(directory)
    return snapshot


def version_hashes(snapshot):
    return {identifier: entry["sha256"] for identifier, entry in snapshot["entries"].items()}


def verify_snapshot(output, snapshot):
    """检查冻结副本和每份登记依赖的原封存摘要。"""
    frozen = SkillLibrary(output / snapshot["path"], version_hashes(snapshot))
    for identifier, entry in snapshot["entries"].items():
        frozen.read(frozen.version_directory(identifier))
        for evidence in entry["admission"].values():
            prior = Path(evidence["path"])
            if load_plan(prior)["plan_id"] != evidence["plan_id"] or any(
                file_hash(prior.parent / "cases" / case / "seal.json") != expected
                for case, expected in evidence["seals"].items()
            ):
                raise ValueError("作为技能入库依据的冻结评测已经变化")
