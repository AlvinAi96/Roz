"""打印评测清单。只读任务定义，不启动仿真或模型。"""

import argparse
import importlib
import json
from pathlib import Path

from roz import settings

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return settings.read(ROOT / relative)


def inventory(*, standard=True, suite=None):
    """只加载选中的基准，清单可以独立检查，无需安装仿真器。"""
    result = {}
    for name in settings.SUITES if suite is None else [suite]:
        settings.suite_dir(name)
        catalog = importlib.import_module(f"scripts.{name}.catalog")
        tasks = read(f"configs/{name}/tasks.json")
        run = settings.validate_run(name, read(f"configs/{name}/run.json"))
        entries = catalog.cases(tasks, run, read)
        if standard and len(entries) != catalog.COUNT:
            raise ValueError(f"{name} 标准清单应有 {catalog.COUNT} 题。自定义清单请用 --custom")
        if not entries or len(set(entries)) != len(entries):
            raise ValueError(f"{name} 数量或初态重复")
        if any(type(seed) is not int or seed < 0 for _, seed in entries):
            raise ValueError(f"{name} 种子无效")
        result[name] = [
            dict(number=i, task=task, seed=seed) for i, (task, seed) in enumerate(entries, 1)
        ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", nargs="?", choices=settings.SUITES)
    parser.add_argument("--json", action="store_true", help="输出可冻结的完整清单")
    parser.add_argument("--custom", action="store_true", help="查看自定义数量的开发清单")
    args = parser.parse_args()
    suites = inventory(standard=not args.custom, suite=args.suite)
    if args.json:
        print(json.dumps(suites, indent=2))
        return
    for suite, rows in suites.items():
        print(f"{suite}  {len(rows)}")
        if args.suite:
            for row in rows:
                print(f"{row['number']:02}  {row['task']}  seed={row['seed']}")


if __name__ == "__main__":
    main()
