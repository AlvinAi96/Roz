"""组装主策略和当前基准的补充，不搜索用户目录或历史经验库。"""

from pathlib import Path

from roz.settings import SUITES


def robot_skill(name="common"):
    if name not in ("common", *SUITES):
        raise ValueError(f"没有对应的操作指引 {name}")
    path = Path(__file__).parent / name / "SKILL.md"
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"操作指引为空 {path}")
    return text
