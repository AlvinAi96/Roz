"""Promote real recorded cases and retrieve them in a new simulator run.

This probes evidence reuse, not improvement in robot or LLM success rate.
"""

import argparse
import json
from pathlib import Path

from roz.cli import parser
from roz.memory.library import ExperienceStore
from roz.runtime.client import command
from roz.runtime.factory import create
from roz.runtime.transport import make_server, start_thread


def selected(root):
    events = [json.loads(line) for line in (Path(root) / "events.jsonl").read_text().splitlines()]
    segment = next(e for e in reversed(events) if e["kind"] == "segment_finished")
    observation = next(e for e in reversed(events) if e["kind"] == "observation" and e.get("frame"))
    ids = [segment["id"], observation["id"]]
    task = next(
        (e for e in reversed(events) if e["kind"] == "check" and e["level"] == "task"), None
    )
    if task is not None:
        ids.append(task["id"])
    return ids


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--run", required=True)
    options.add_argument("--success-run", required=True)
    options.add_argument("--failure-run", required=True)
    options.add_argument("--store")
    args = options.parse_args()
    store_path = Path(
        args.store or Path(args.run).resolve().parent / "experiences.sqlite3"
    ).resolve()
    store = ExperienceStore(store_path)
    conditions = {"stage": "lift", "object": "box", "contact": "supported_payload"}
    saved = []
    for source, summary in (
        (args.failure_run, "支撑接触阻断了已抓持物体的抬升规划"),
        (args.success_run, "支撑接触有界脱离后的抬升记录支持任务成功"),
    ):
        saved.append(
            store.add(
                source,
                {
                    "summary": summary,
                    "conditions": conditions,
                    "evidence_events": selected(source),
                    "approach": "确认抓持，检查起始支撑，再规划并跟踪向上运动",
                    "possible_cause": "支撑接触处理与结果相关；这不是独立因果实验",
                    "caveats": "Panda/箱形物体仿真案例；适用条件由 Agent 声明，当前任务仍需新观测和验证",
                },
            )
        )
    config = parser().parse_args(
        [
            "host",
            "--run",
            args.run,
            "--backend",
            "robosuite-lift-joint",
            "--seed",
            "2",
            "--experience-store",
            str(store_path),
            "--seconds",
            "180",
        ]
    )
    runtime = create(config)
    runtime.meta["agent"] = "scripted experience evidence-reuse integration probe"
    runtime.records.artifact("run.json", runtime.meta)
    server = make_server(runtime)
    start_thread(server)
    try:
        command(
            args.run,
            {
                "command": "plan",
                "stages": [
                    {"id": "reuse", "goal": "inspect prior support-contact cases before planning"}
                ],
            },
        )
        pose = command(args.run, {"command": "observe"})["observation"]["eef"]
        expected = [value["id"] for value in saved]
        code = (
            "cases=search_experience('支撑接触 抬升', "
            + repr(conditions)
            + ")\n"
            + "found={c['id'] for c in cases['matches']}\nassert set("
            + repr(expected)
            + ") <= found\nresult=task_context()"
        )
        result = command(
            args.run,
            {
                "command": "execute",
                "segment": {
                    "id": "reuse",
                    "code": code,
                    "estimated_actions": 0,
                    "timeout_s": 30,
                    "preconditions": [],
                    "postconditions": [{"kind": "eef_at", "position": pose, "tolerance": 0.001}],
                },
            },
        )
        if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
            raise RuntimeError("experience reuse probe failed; inspect run evidence")
        report = {
            "run": str(runtime.records.root),
            "saved_cases": saved,
            "reused_cases": runtime.memory["experience_uses"],
            "actions": runtime.actions,
            "programs": runtime.programs,
            "robot_task": "NOT_CHECKED; retrieval only",
        }
        runtime.records.artifact("experience-probe.json", report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        server.shutdown()
        server.server_close()
        runtime.backend.close()


if __name__ == "__main__":
    main()
