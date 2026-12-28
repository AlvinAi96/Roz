"""在 RoboTwin 工作目录启动单回合，进程退出前封存原生判定。"""

import argparse
import hashlib
import json
import time
from pathlib import Path

from roz import settings
from roz.agent.provider import ProductClient
from roz.benchmarks.robotwin.adapter import INTERFACE, LIMITS
from roz.benchmarks.robotwin.backend import (
    task_names,
    first_stable,
    instruction,
    RobotPort,
    score_final,
)
from roz.benchmarks.robotwin.episode import Episode
from roz.benchmarks.robotwin.checkpoint import capture
from roz.records.redaction import redact
from roz.runtime.checkpoint.record import recording
from roz.runtime.policy import Policy, mode


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


def configured_tasks():
    """配置决定可选任务及顺序，上游环境决定任务是否可运行。"""
    tasks = settings.read(settings.suite_dir("robotwin") / "tasks.json")["tasks"]
    if not isinstance(tasks, list) or not tasks or not all(isinstance(t, str) for t in tasks):
        raise ValueError("RoboTwin 需要非空任务列表")
    if len(set(tasks)) != len(tasks):
        raise ValueError("RoboTwin 任务重复")
    missing = set(tasks) - set(task_names())
    if missing:
        raise ValueError(f"RoboTwin 环境缺少任务 {sorted(missing)}")
    return tasks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=configured_tasks())
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=settings.run_config("robotwin")["start_seed"])
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("种子不能为负")
    args.out.mkdir(parents=True, exist_ok=False)
    t0 = time.monotonic()

    selected = mode()
    tool, notes = INTERFACE.describe(selected)
    summary = dict(
        policy_mode=selected,
        policy_sha256=hashlib.sha256(
            json.dumps([INTERFACE.profile.instructions(), notes, tool], sort_keys=True).encode()
        ).hexdigest(),
        task=args.task,
        requested_seed=args.seed,
        seed=None,
        skipped_seeds=[],
        instruction=instruction(args.task),
        native="UNKNOWN",
    )
    client = ProductClient(model_config=settings.model_config())
    try:
        env, summary["seed"] = first_stable(args.task, args.seed, summary["skipped_seeds"])
        episode = Episode(RobotPort(env), args.out)
        client.open()
        t1 = time.monotonic()
        case = dict(task=args.task, seed=summary["seed"])
        with recording(
            args.out, INTERFACE, case, LIMITS["seconds"], lambda: capture(env, episode)
        ) as before:
            policy = Policy(INTERFACE, episode.handle, args.out, selected, before_action=before)
            reply = policy.run(client, summary["instruction"], timeout=LIMITS["seconds"])
        episode.closed = True
        save(args.out / "agent.json", reply)
        trace = args.out / "events.jsonl"
        if trace.is_file():
            summary["events_sha256"] = hashlib.sha256(trace.read_bytes()).hexdigest()
        summary["segmentation"] = "sam3" if episode.objects.segmenter is not None else "disabled"
        summary.update(
            status=reply["status"],
            steps=env.take_action_cnt,
            calls=episode.count,
            model=reply["model"],
            usage=reply["provider_usage"],
            online_s=time.monotonic() - t1,
        )
        if reply["status"] == "completed" and env.take_action_cnt:
            summary["end_reason"] = episode.end_reason or "model_return"
            summary["native"] = score_final(env, summary["end_reason"])
    finally:
        client.close()
        summary["elapsed_s"] = time.monotonic() - t0
        report = redact(summary)
        save(args.out / "result.json", report)
        print(report, flush=True)
    return 0 if summary["native"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
