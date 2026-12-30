"""离线统计四套基准的模型短程序。只读会话回执，不运行程序，不修改原判。"""

import argparse
import json
from pathlib import Path


RECEIPTS = (
    "private/codex-policy-result.json",  # LIBERO-PRO
    "agent.json",  # RoboTwin
    "receipt.json",  # RoboDojo
    "policy.json",  # BEHAVIOR
)
REJECTIONS = (
    "RejectedProgram",
    "INVALID_ARGUMENT",
    "操作名或参数未获允许",
    "程序只接受 goal 和 code",
    "需要 1 到 16000 字符的源码",
)


def outcome(payload, reply):
    """按外层 execute 回执分类。程序自行返回的 result 可以是任意值。"""
    if isinstance(payload, dict) and "segment" in payload and "calls" not in reply:
        # 旧版程序段独立记录 Python 进程状态和任务后置条件。
        program = (reply.get("result") or {}).get("program") or {}
        return {"PASS": "completed", "FAIL": "failed_programs"}.get(
            program.get("status"), "unknown"
        )
    if reply.get("incident") or reply.get("error") in REJECTIONS:
        return "rejected"
    if reply.get("error") == "操作预算不足，停止本段":
        return "stopped"
    if reply.get("error"):
        # 进入解释器后，即使第一次 call 前发生算术异常，回执也含 calls=0。
        return "failed_programs" if "calls" in reply else "rejected"
    if reply.get("stopped") is True:
        last = reply.get("last") or {}
        if not last or last.get("status") == "UNKNOWN":
            return "unknown"
        feedback = last.get("feedback") or {}
        if (
            last.get("status") in ("FAIL", "ERROR")
            or last.get("error")
            or feedback.get("status") == "tracking_error"
        ):
            return "action_failed"
        return "stopped"
    if "result" in reply and "calls" in reply:
        return "completed"
    return "unknown"


def program_stats(transcript):
    counts = dict(
        requests=0,
        completed=0,
        failed_programs=0,
        rejected=0,
        action_failed=0,
        stopped=0,
        unknown=0,
    )
    for entry in transcript:
        args = entry.get("arguments") or {}
        if (
            entry.get("tool") == "robot"
            and isinstance(args, dict)
            and args.get("command") == "execute"
        ):
            counts["requests"] += 1
            counts[outcome(args.get("payload"), entry.get("reply") or {})] += 1
    return counts


def summarize(run):
    paths = [run / name for name in RECEIPTS if (run / name).is_file()]
    log = run / "policy-events.jsonl"
    if len(paths) > 1 or (not paths and not log.is_file()):
        raise ValueError("请指定含一份模型回执的单个运行目录")
    transcript = json.loads(paths[0].read_bytes())["tool_transcript"] if paths else []
    stats = program_stats(transcript)
    # 以 robot 请求编号匹配，跳过不进入策略的内置资源发现。中断后未回包的请求记未知。
    if log.is_file():
        calls = [t["arguments"] for t in transcript if t.get("tool") == "robot"]
        previous = 0
        with log.open(encoding="utf-8") as stream:
            for line in stream:
                event = json.loads(line)
                if event.get("command") != "execute":
                    continue
                request = event["request"]
                if type(request) is not int or request <= previous:
                    raise ValueError("程序请求编号重复或乱序")
                previous = request
                if request > len(calls):
                    stats["unknown"] += 1
                    stats["requests"] += 1
                elif calls[request - 1].get("command") != "execute":
                    raise ValueError("程序请求与回执编号不一致")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="单个回合目录")
    print(json.dumps(summarize(parser.parse_args().run), indent=2))
