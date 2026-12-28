"""离线检查默认配置。只读静态声明，不启动模型或仿真。"""

import argparse
import json
from pathlib import Path

from roz import settings
from . import interface_for


def describe(name):
    from roz.runtime.policy import mode

    interface = interface_for(name)
    profile = interface.profile
    enabled = interface.profile.operations
    selected = mode()
    tool, _ = interface.describe(selected)
    return {
        "benchmark": name,
        "mode": selected,
        "commands": tool["inputSchema"]["properties"]["command"]["enum"],
        "arms": profile.arms,
        "entry": tool["name"],
        "enabled": {
            category: [op for op in ops if op in enabled] for category, ops in profile.groups
        },
        "checks": [rule.code for rule in profile.checks.active(enabled)],
        "optional_diagnostics": sorted(profile.checks.diagnostics & enabled),
        "missing_diagnostics": sorted(profile.checks.unavailable),
        "disabled_by_default": sorted({op for _, ops in profile.groups for op in ops} - enabled),
    }


def effective(name):
    data = describe(name)
    folder = settings.suite_dir(name)
    return {
        "benchmark": name,
        "configs": str(folder),
        "policy": {**settings.policy(), "mode": data["mode"]},
        "run": settings.run_config(name),
        "tasks": str(folder / "tasks.json"),
        "tools": str(folder / "tools.json"),
        "skills": [
            str(Path(__file__).parents[1] / "skills" / scope / "SKILL.md")
            for scope in ("common", name)
        ],
        "interface": data,
    }


def show(name):
    if name:
        print(json.dumps(effective(name), indent=2, ensure_ascii=False))
        return
    print(f"配置目录  {settings.ROOT}")
    for suite in settings.SUITES:
        cfg = effective(suite)
        policy = cfg["policy"]
        print(
            suite,
            policy["model"],
            policy["model_reasoning_effort"],
            policy["mode"],
            f"{cfg['run']['limits']['seconds']} 秒",
            sep="  ",
        )
    print("运行 roz config <基准名> 查看本套配置和模型可用操作。")


def main():
    installed = settings.SUITES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=installed)
    args = parser.parse_args()
    names = [args.name] if args.name else installed
    print(json.dumps([describe(name) for name in names], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
