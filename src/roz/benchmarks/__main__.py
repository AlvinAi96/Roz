"""离线检查默认配置。只读静态声明，不启动模型或仿真。"""

import argparse
import importlib
import json
from pathlib import Path


def describe(name):
    adapter = importlib.import_module(f"roz.benchmarks.{name}.adapter")
    profile = adapter.PROFILE
    enabled = profile.operations
    if name == "libero_pro":
        enabled = adapter.session_tools({}, vla=False, learned=False)
    from roz.runtime.policy import mode

    selected = mode()
    tool = (
        adapter.model_tool(selected)
        if name == "libero_pro"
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


def main():
    installed = sorted(p.parent.name for p in Path(__file__).parent.glob("*/profile.json"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=installed)
    args = parser.parse_args()
    names = [args.name] if args.name else installed
    print(json.dumps([describe(name) for name in names], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
