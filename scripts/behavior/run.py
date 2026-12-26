"""两项抓取子任务的独立调度和复核。"""

import argparse
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from protocol import (
    ASSETS,
    TASKS,
    HARNESS,
    BEHAVIOR,
    LIMITS,
    SEEDS,
    SMOKE_SEED,
    plan,
    read,
    save,
    sha,
    verify,
    compare,
)


def check_disk():
    data = Path(os.environ["OMNIGIBSON_DATA_PATH"]).resolve(strict=True)
    disk = data.stat().st_dev
    if disk == Path("/").stat().st_dev:
        raise RuntimeError("拒绝在系统盘运行")
    for name in ["TMPDIR", "HF_HOME", "XDG_CACHE_HOME", "OMNIGIBSON_APPDATA_PATH"]:
        path = Path(os.environ[name])
        if not path.is_absolute() or path.resolve(strict=True).stat().st_dev != disk:
            raise RuntimeError(f"{name} 必须指向数据盘")
    return data


def preflight(data):
    from cap_harness.behavior.registry import BehaviorTaskRegistry
    import cap_harness
    import importlib.util

    for directory, rev in [
        (Path(cap_harness.__file__).parent, HARNESS),
        (Path(importlib.util.find_spec("omnigibson").origin).parent, BEHAVIOR),
    ]:
        if (
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=directory, text=True).strip()
            != rev
        ):
            raise RuntimeError(directory)
        subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "."], cwd=directory, check=True)
    reg = BehaviorTaskRegistry()
    for t, prompt in TASKS.items():
        m = reg.resolve(t)
        if m.language != prompt or set([*SEEDS, SMOKE_SEED]) - set(reg.instance_ids(m, data)):
            raise ValueError(t)
    for name, digest in ASSETS.items():
        if (data / name / ".verified").read_text().strip() != digest:
            raise RuntimeError(f"{name} 未校验")
    if not (data / "omnigibson.key").is_file():
        raise RuntimeError("数据许可未安装")


def launch(root, case, mode):
    root.mkdir()
    cmd = [
        sys.executable,
        str(Path(__file__).with_name("episode.py").resolve()),
        str(root),
        case["task"],
        str(case["seed"]),
        mode,
    ]
    print(time.strftime("%F %T"), mode, root.name, flush=True)
    with (root / "host.log").open("xb") as log:
        p = subprocess.Popen(
            cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            if p.wait(timeout=LIMITS["host_seconds"]):
                raise RuntimeError(root / "host.log")
        except BaseException:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            raise


def arguments(argv=None):
    """小批验收只截取原计划前缀，不能选种子、调顺序或覆盖旧结果。"""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode", choices=["plan", "check", "smoke", "dev", "formal", "report"])
    args.add_argument("--series", default="v1")
    args.add_argument("--task", choices=TASKS, help="只运行一个开发或自检场景")
    args.add_argument("--max-cases", type=int, help="formal 累计执行到冻结计划的第 N 项")
    opt = args.parse_args(argv)
    if opt.task and opt.mode not in ("dev", "smoke"):
        args.error("--task 仅适用于 dev 或 smoke")
    if opt.max_cases is not None and (opt.mode != "formal" or opt.max_cases < 1):
        args.error("--max-cases 仅适用于 formal，必须为正整数")
    if not opt.series.isascii() or not opt.series.isalnum():
        args.error("series")
    return opt


def main():
    opt = arguments()
    spec = plan()
    if opt.max_cases is not None and opt.max_cases > len(spec["cases"]):
        raise ValueError("超过冻结计划的总题数")
    if opt.mode == "plan":
        print(spec)
        return
    data = check_disk()
    if opt.mode != "report":
        preflight(data)
    if opt.mode == "check":
        return
    runs = data.parent / "runs"
    runs.mkdir(exist_ok=True)
    if runs.resolve().stat().st_dev != data.stat().st_dev:
        raise RuntimeError("输出目录必须在数据盘")
    with (runs / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        formal = opt.mode in ("formal", "report")
        batch = runs / opt.series / ("formal" if formal else opt.mode)
        frozen = batch / "plan.json"
        if opt.mode != "report" and not batch.exists():
            batch.mkdir(parents=True)
            save(frozen, spec)
        if read(frozen) != spec:
            raise RuntimeError("计划或代码已变更")
        fingerprint = sha(frozen)
        if opt.mode == "formal":
            for task in TASKS:
                test = read(batch.parent / "smoke" / f"{task}-{SMOKE_SEED:02}" / "result.json")
                if test["plan"] != fingerprint or test["status"] != "smoke":
                    raise RuntimeError("需通过同版开发检查")
        rows = []
        cases = spec["cases"] if formal else [dict(task=t, seed=SMOKE_SEED) for t in TASKS]
        for case in cases[: opt.max_cases]:
            if opt.task and case["task"] != opt.task:
                continue
            root = batch / f"{case['task']}-{case['seed']:02}"
            if not root.exists():
                if opt.mode == "report":
                    continue
                launch(root, case, opt.mode)
            if formal:
                rows.append(verify(root, case, fingerprint))
            else:
                result = read(root / "result.json")
                if (
                    result["status"] != opt.mode
                    or result["case"] != case
                    or result["plan"] != fingerprint
                ):
                    raise ValueError(root)
        if formal:
            summary = compare(rows)
            # 短前缀复核不覆盖已有的完整统计。
            if opt.max_cases is None or opt.max_cases == len(cases):
                save(batch / "comparison.json", summary)
            print(summary)


if __name__ == "__main__":
    main()
