"""模型可用时才创建评测目录。独立探针不读取任务内容。"""

import ast
import os
import subprocess
import sys
import time
from pathlib import Path

D = Path(__file__).resolve().parent


def ready(s):
    try:
        a = ast.literal_eval(s.strip().splitlines()[-1])
        return (
            (a["status"], a["model"], a["reasoning_effort"])
            == ("completed", "gpt-6.3-astra", "medium")
            and not a.get("error")
            and bool(a.get("provider_usage"))
        )
    except (IndexError, TypeError, KeyError, SyntaxError, ValueError):
        return False


def wait_for_service(n):
    status = Path(os.environ["WORK"]) / "waiting.txt"
    for j, wait in enumerate([0, 60, 180, 300, 600, 900]):
        status.write_text(f"第 {n} 题启动前检查模型服务，第 {j + 1} 次")
        if wait:
            time.sleep(wait)
        log = Path(os.environ["WORK"]) / "checks" / f"{n}-{time.time_ns()}.log"
        with log.open("x") as f:
            proc = subprocess.run(
                [sys.executable, "-u", D / "health.py"], cwd=D, stdout=f, stderr=subprocess.STDOUT
            )
        if proc.returncode == 0 and ready(log.read_text()):
            status.unlink(missing_ok=True)
            print(time.ctime(), n, "service ready", flush=True)
            return
        print(time.ctime(), n, "service unavailable", flush=True)
    status.write_text(f"第 {n} 题尚未启动，模型服务检查连续失败，队列暂停")
    raise RuntimeError("model unavailable")
