"""记录可执行源码、模型指引、页面和生效配置。排除开发说明和历史结果。"""

import hashlib
from pathlib import Path

from roz import settings

# 只读取随项目交付的配置，不把同目录的账号文件名或摘要写入运行记录。
CONFIG_FILES = (
    "policy.json",
    "examples/tabletop.yaml",
    "examples/libero_agent.yaml",
    "examples/libero_manual.yaml",
    "examples/libero_programs.yaml",
    *(f"{suite}/{name}.json" for suite in settings.SUITES for name in ("run", "tasks", "tools")),
)


def provenance():
    base = Path(__file__).parents[1]
    files = {
        path.relative_to(base).as_posix(): path
        for path in base.rglob("*")
        if path.suffix in (".py", ".html", ".css", ".js") or path.name in ("SKILL.md", "deploy.yml")
    }
    for name in CONFIG_FILES:
        files["configs/" + name] = settings.ROOT / name
    return {
        name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())
    }
