"""记录可执行源码、模型指引、页面和生效配置。排除开发说明和历史结果。"""

import hashlib
from pathlib import Path

from roz import settings


def provenance():
    base = Path(__file__).parents[1]
    files = {
        path.relative_to(base).as_posix(): path
        for path in base.rglob("*")
        if path.suffix in (".py", ".html", ".css", ".js", ".yml") or path.name == "SKILL.md"
    }
    for path in settings.ROOT.rglob("*"):
        if path.suffix not in {".json", ".yaml"}:
            continue
        files["configs/" + path.relative_to(settings.ROOT).as_posix()] = path
    return {
        name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())
    }
