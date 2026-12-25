"""独立宿主的单次执行守卫。仅在正式评测进程内导入。"""

import json
import os
from pathlib import Path
import runpy

from env.seed_manager.seed_manager import SeedManager
from roz.benchmarks.robodojo.checks.scene import RULE, initial, layout
from roz.checks.schema import Paused

original = SeedManager.get_seeds


def once(self, max_count=None):
    root = Path(os.environ["ROZ_DOJO_EPISODE_DIR"])

    def reject(event):
        with (root / "scene-rejected.jsonl").open("a") as stream:
            print(json.dumps(event.host(), default=str), file=stream)
        raise Paused(event)

    if event := initial(self.idx, self.eval_seed, self.num_envs, max_count):
        reject(event)
    seeds = original(self, max_count)
    try:
        filename = Path(self.seed_info[0]["scene_layout"]).name
    except (KeyError, IndexError, TypeError, AttributeError):
        filename = None
    if event := layout(seeds, filename, self.task_name):
        reject(event)
    try:
        with (root / "layout.json").open("x") as stream:
            json.dump(dict(seed=self.eval_seed, layout=seeds, task=self.task_name), stream)
    except FileExistsError:
        reject(RULE.event(expected="fresh", actual="layout.json already exists"))
    return seeds


if __name__ == "__main__":
    SeedManager.get_seeds = once
    runpy.run_path("src/eval_client/main.py", run_name="__main__")
