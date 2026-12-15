"""已通过独立验证的技能版本。冻结文件和验证报告一起登记。"""

import hashlib
import json
import re
import shutil
from pathlib import Path

from roz.memory.library import EvidenceError, file_hash, strings_map, terms
from roz.records.store import atomic_json, digest


class SkillLibrary:
    """保存已验证的不可变技能版本，读取时复核内容和报告摘要。"""

    def __init__(self, root, frozen_hashes=None):
        self.root = Path(root).resolve()
        self.frozen_hashes = None if frozen_hashes is None else dict(frozen_hashes)

    @staticmethod
    def identity(name, version):
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name):
            raise ValueError("技能名只允许小写字母、数字、连字符及下划线")
        if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise ValueError("技能版本需要 MAJOR.MINOR.PATCH")
        return name + "@" + version

    def version_directory(self, identifier):
        """将完整版本号映射到库内目录，拒绝别名及指向库外的路径。"""
        name, _, version = identifier.partition("@")
        self.identity(name, version)
        path = self.root / name / version
        if path.resolve() != path:
            raise EvidenceError("技能版本目录不可使用符号链接")
        return path

    def register(self, name, version, summary, conditions, report, variant, plan_path):
        """通过预定门槛后才登记。每版独立，重复入库返回已核对的原版本。"""
        import fcntl
        import tempfile

        skill_id = self.identity(name, version)
        if report.get("status") != "PASS":
            raise ValueError("入库验证未通过")
        if not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 2000:
            raise ValueError("需要简短技能说明")
        conditions = strings_map(conditions, "conditions")
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.root / name / version
        target.parent.mkdir(exist_ok=True)
        with (self.root / ".register.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with tempfile.TemporaryDirectory(prefix=".candidate-", dir=self.root) as temp:
                stage = Path(temp) / version
                stage.mkdir()
                atomic_json(stage / "validation.json", report)
                description = "# " + name + "\n\n" + summary.strip() + "\n"
                if variant["kind"] == "program":
                    source = Path(plan_path).parent / variant["file"]
                    script = stage / "program.py"
                    shutil.copyfile(source, script)
                    if file_hash(script) != variant["sha256"]:
                        raise EvidenceError("冻结程序在入库时发生变化")
                else:
                    doc = variant["experience"]
                    atomic_json(stage / "experience.json", doc)
                    description += "\n" + doc["approach"] + "\n"
                (stage / "SKILL.md").write_text(description, encoding="utf-8")
                payload = {
                    "id": skill_id,
                    "name": name,
                    "version": version,
                    "summary": summary.strip(),
                    "conditions": conditions,
                    "kind": variant["kind"],
                    "validation_plan": report["candidate_plan"],
                    "files": {p.name: file_hash(p) for p in stage.iterdir()},
                }
                atomic_json(stage / "manifest.json", {**payload, "sha256": digest(payload)})
                if target.exists():
                    fitted = self.read(target)
                    if fitted["sha256"] != digest(payload):
                        raise ValueError("同一技能版本已有不同证据，请递增版本")
                    return fitted
                stage.rename(target)
                return self.read(target)

    def read(self, directory):
        """拒绝篡改的版本，完整报告与技能内容必须同时存在。"""
        directory = Path(directory)
        manifest = json.loads((directory / "manifest.json").read_text())
        payload = {k: v for k, v in manifest.items() if k != "sha256"}
        if manifest["sha256"] != digest(payload):
            raise EvidenceError("技能清单摘要不符")
        expected = {
            "SKILL.md",
            "validation.json",
            "program.py" if manifest["kind"] == "program" else "experience.json",
        }
        if manifest["id"] != self.identity(
            manifest["name"], manifest["version"]
        ) or expected != set(manifest["files"]):
            raise EvidenceError("技能标识或文件清单无效")
        for name, expected_hash in manifest["files"].items():
            path = directory / name
            if path.is_symlink() or not path.is_file() or file_hash(path) != expected_hash:
                raise EvidenceError("技能版本的文件摘要不符")
        report = json.loads((directory / "validation.json").read_text())
        if report["status"] != "PASS" or report["candidate_plan"] != manifest["validation_plan"]:
            raise EvidenceError("缺少对应的入库验证")
        if self.frozen_hashes is not None and (
            directory != self.version_directory(manifest["id"])
            or self.frozen_hashes.get(manifest["id"]) != manifest["sha256"]
        ):
            raise EvidenceError("技能与冻结的版本或摘要不符")
        return manifest

    def search(self, query, context, limit=5):
        """按适用条件和任务、工具或失败描述检索已验证条目。"""
        wanted = terms(query)
        if not wanted or not 1 <= limit <= 10:
            raise ValueError("搜索词不能为空，结果数在 1 到 10 之间")
        context = strings_map(context, "context")
        matches = []
        rejected = []
        manifests = (
            sorted(self.root.glob("*/*/manifest.json"))
            if self.frozen_hashes is None
            else [
                self.version_directory(key) / "manifest.json" for key in sorted(self.frozen_hashes)
            ]
        )
        for directory in manifests:
            try:
                version = self.read(directory.parent)
            except (OSError, ValueError, KeyError, TypeError) as error:
                rejected.append(
                    {"path": str(directory.relative_to(self.root)), "reason": str(error)}
                )
                continue
            if any(context.get(k) != v for k, v in version["conditions"].items()):
                continue
            overlap = wanted & terms(version["summary"] + " " + version["name"])
            if overlap:
                matches.append((len(overlap), version))
        matches.sort(key=lambda item: (-item[0], item[1]["id"]))
        return dict(matches=[version for _, version in matches[:limit]], rejected=rejected)

    def materialize(self, version):
        """通过受限工具交付代码原文。每次检索都按入库摘要核对。"""
        directory = self.root / version["name"] / version["version"]
        current = self.read(directory)
        if current != version:
            raise EvidenceError("技能版本在检索期间发生变化")
        name = "program.py" if current["kind"] == "program" else "SKILL.md"
        contents = (directory / name).read_bytes()
        if hashlib.sha256(contents).hexdigest() != version["files"][name]:
            raise EvidenceError("技能内容摘要不符")
        if len(contents) > 16384:
            raise EvidenceError("技能正文超过工具响应上限")
        return {**current, "body": contents.decode("utf-8")}
