"""冻结实际执行的源码和网页版本。"""

import hashlib
from pathlib import Path


def provenance():
    base = Path(__file__).parents[1]
    manifest = {
        str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(base.rglob("*"))
        if p.suffix in (".py", ".html", ".css", ".js") or p.name in {"profile.json", "SKILL.md"}
    }
    from roz.agent.skill import robot_skill

    manifest["robot-use/SKILL.md"] = hashlib.sha256(robot_skill().encode()).hexdigest()
    return manifest
