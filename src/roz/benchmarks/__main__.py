"""离线检查默认配置。只读静态声明，不启动模型或仿真。"""

import argparse
import importlib
import json
from pathlib import Path

from roz import settings


def describe(name):
    adapter = importlib.import_module(f"roz.benchmarks.{name}.adapter")
    profile = adapter.PROFILE
    enabled = profile.operations
    if name == "libero":
        enabled = adapter.session_tools({}, vla=False, learned=False)
    from roz.runtime.policy import mode

    selected = mode()
    tool = (
        adapter.model_tool(selected)
        if name == "libero"
        else adapter.INTERFACE.describe(selected)[0]
    )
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
        "disabled_by_default": sorted(profile.operations - enabled),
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
