"""只加载产品随附的通用操作说明，排除对照资料和工作站上的个人技能。"""

import sys
from pathlib import Path


def robot_skill():
    """源码和安装包使用同一个文件，缺失时在启动模型之前报错。"""
    source = Path(__file__).resolve().parents[3]
    if (source / "pyproject.toml").is_file() and (
        source / "src/roz/agent/skill.py"
    ).resolve() == Path(__file__).resolve():
        path = source / ".agents/skills/robot-use/SKILL.md"
    else:
        path = Path(sys.prefix) / "share/roz/robot-use/SKILL.md"
    return path.read_text(encoding="utf-8")
