"""生成与默认会话相符的检查清单，不加载仿真或模型。"""

import argparse
import importlib
from pathlib import Path

from roz.benchmarks.__main__ import describe
from .registry import COMMON

HERE = Path(__file__).parent


def render():
    lines = [
        "# 自动检查清单",
        "",
        "先读[编写规范](../../../docs/check-standard.md)，再查[公共规则](common/README.md)和下方基准入口。"
        "从仓库根目录执行 `PYTHONPATH=src python -m roz.checks --write` 更新本页，请勿手改。",
        "",
        "[schema.py](schema.py) 定义事件和可见字段。[registry.py](registry.py) 校验适配器声明的输入源、"
        "规则和 profile.json。下表来自每个适配器默认启用的操作及其检查声明。"
        "模型收到非暂停事件的 code、action、next 及表中附加字段。暂停事件仅交宿主。",
        "",
        "| 事件 | 触发阶段与对象 | 输入 | 判据 | 当前处置 | 任务处置 | 模型附加字段 |",
        "|---|---|---|---|---|---|---|",
    ]
    rules = {rule.code: rule for rule in COMMON}
    sections = []
    for path in sorted((HERE.parent / "benchmarks").glob("*/profile.json")):
        name = path.parent.name
        data = describe(name)
        checks = importlib.import_module(f"roz.benchmarks.{name}.adapter").PROFILE.checks
        for rule in checks.rules:
            if rule.code in rules and rules[rule.code] != rule:
                raise ValueError(f"同码异义 {rule.code}")
            rules[rule.code] = rule
        sections.extend(
            [
                "",
                f"## [{name}](../benchmarks/{name}/checks/README.md)",
                "",
                f"模型入口 `{data['entry']}`。默认自动检查 " + "、".join(data["checks"]) + "。",
                "",
                "可选独立诊断 " + ("、".join(data["optional_diagnostics"]) or "无") + "。",
                "",
            ]
        )
        sections.extend(
            f"- {category}　{', '.join(ops)}" for category, ops in data["enabled"].items() if ops
        )
        if data["missing_diagnostics"]:
            sections.append("- 缺少实现，已移除 " + ", ".join(data["missing_diagnostics"]))
    for r in rules.values():
        lines.append(
            f"| {r.code} | {r.stage} · {r.target} | {', '.join(r.inputs)} | {r.criterion} | "
            f"{r.action} | {r.disposition.value} | {', '.join(r.fields) or '无'} |"
        )
    return "\n".join(lines + sections) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        (HERE / "README.md").write_text(render(), encoding="utf-8")
    else:
        print(render(), end="")
