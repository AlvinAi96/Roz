"""每项任务从同一初始种子开始，实际成功构建的种子由环境记录。"""

import re

COUNT = 50


def cases(tasks, run, read):
    names = tasks["tasks"]
    if not isinstance(names, list) or not all(
        isinstance(task, str) and re.fullmatch(r"[a-z][a-z0-9_]*", task) for task in names
    ):
        raise ValueError("无效的 RoboTwin 任务名")
    return [(task, run["start_seed"]) for task in names]
