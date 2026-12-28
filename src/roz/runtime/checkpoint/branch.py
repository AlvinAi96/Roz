"""在新目录重跑一个获准的操作或短程序。无模型客户端，不能写回原回合。"""

import importlib
import json
from pathlib import Path
import time

from roz import settings
from roz.checks.common.budget import deadline
from roz.runtime.policy.operations import MAX_CALLS
from .archive import Archive, checked, digest, encoded, write


class Source:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        self.archive = Archive(self.root)
        if not (self.archive.root / "index.json").is_file():
            raise ValueError("缺少已封存的检查点。请选择新版本已结束的回合目录")
        card = settings.read(self.archive.root / "index.json")
        data = card["index"]
        if data["schema"] != 1 or card["sha256"] != digest(encoded(data)):
            raise ValueError("快照清单不完整或格式不支持")
        self.index = data
        self.suite = data["suite"]
        settings.suite_dir(self.suite)
        self.events = checked(self.root / "policy-events.jsonl", data["events"])
        self.sha256 = card["sha256"]

    def read(self, number):
        if type(number) is not int or number < 1 or str(number) not in self.index["files"]:
            raise ValueError("没有该操作的快照，请先查看 checkpoints")
        raw = checked(self.archive.root / f"{number:03d}.json", self.index["files"][str(number)])
        ticket = json.loads(raw)
        end = ticket["prefix"]
        if not 0 < end <= len(self.events) or self.events[end - 1] != 10:
            raise ValueError("快照对应的操作记录不完整")
        row = json.loads(self.events[self.events.rfind(b"\n", 0, end - 1) + 1 : end])
        if (
            row["benchmark"] != self.suite
            or row["submitted"] != ticket["command"]
            or row["operation"] != number
            or any(row[key] != ticket[key] for key in ("operation", "mode", "request"))
        ):
            raise ValueError("快照与原操作不符")
        return ticket


def _manual(root):
    # 手工提交的脚本没有模型的逐操作日志。日志已存在但快照不完整时必须拒绝。
    return (root / "run.json").is_file() and not (root / "policy-events.jsonl").exists()


def listing(root):
    root = Path(root)
    if _manual(root):
        from roz.records.store import read_events

        events, _ = read_events(root / "events.jsonl")
        return [
            dict(segment=e["segment_no"], step=e["env_step"], method="checkpoint")
            for e in events
            if e["kind"] == "segment_started"
            and (root / "private" / f"failure-{e['segment_no']:03d}.json").is_file()
        ]
    source = Source(root)
    rows = []
    for n in map(int, source.index["files"]):
        x = source.read(n)
        rows.append(
            dict(
                segment=n,
                request=x["request"],
                step=x.get("step"),
                method=x.get("method", "unavailable"),
                operation=x["command"],
            )
        )
    return rows


class Branch:
    def __init__(self, source, segment, output, request=None):
        self.source = Source(source)
        self.case = self.source.index["case"]
        if self.case is None:
            # 有独立宿主的回合只在离线恢复时读取任务编号和初态。
            from roz.records.store import evaluator_metadata

            meta = evaluator_metadata(self.source.root / "run.json")
            self.case = {"task": meta["backend"], "seed": meta.get("seed")}
        if (
            not isinstance(self.case["task"], str)
            or not self.case["task"]
            or type(self.case["seed"]) is not int
            or self.case["seed"] < 0
        ):
            raise ValueError("原任务或种子无效")
        self.out = Path(output).resolve()
        if self.out.exists() or self.out.is_relative_to(self.source.root):
            raise ValueError("请选择原记录以外、尚不存在的调试目录")
        t = self.ticket = self.source.read(segment)
        if "unavailable" in t:
            raise ValueError("该操作未成功存档，不能跳过校验")
        if not (
            all(
                type(t[key]) is int
                for key in ("step", "steps_limit", "position", "operation", "request")
            )
            and 0 <= t["step"] < t["steps_limit"]
            and 0 < t["seconds_left"] <= self.source.index["seconds"]
            and 1 <= t["position"] <= MAX_CALLS
            and 1 <= t["operation"] <= self.source.index["calls"]
            and 1 <= t["request"] <= self.source.index["calls"]
        ):
            raise ValueError("操作时的预算无效或已耗尽")
        self.revised = request is not None
        self.operation = t["command"] if request is None else request
        if not isinstance(self.operation, dict):
            raise ValueError("替换请求应为操作对象或受限程序")
        self.state = self.source.archive.unpack(t["state"])

    def begin(self):
        t = self.ticket
        self.out.mkdir(mode=0o700, parents=True)
        write(
            self.out / "development.json",
            encoded(
                dict(
                    phase="development",
                    benchmark=self.source.suite,
                    source_sha256=self.source.sha256,
                    operation=t["operation"],
                    step=t["step"],
                    revised=self.revised,
                )
            ),
        )

    def run(self, interface, handler, steps, *, before, method="checkpoint"):
        """适配器先恢复并核验现场，再调用本方法。只执行替换请求，不重放其后动作。"""
        from roz.runtime.policy import Policy

        t = self.ticket
        if (
            interface.profile.benchmark != self.source.suite
            or interface.limit != self.source.index["calls"]
            or steps() != t["step"]
        ):
            raise ValueError("当前适配器、原操作上限或步数与快照不符")
        policy = Policy(interface, handler, self.out, t["mode"])
        policy.program_limit = MAX_CALLS - (t["position"] - 1)
        policy.observed = True
        policy.used, policy.requests = t["operation"] - 1, t["request"] - 1
        op = self.operation
        # 单项操作也可能有 command 参数，例如夹爪的 open / close。
        if "command" in op and "op" not in op:
            if set(op) != {"command", "payload"} or op["command"] not in ("execute", "tool"):
                raise ValueError("调试请求仅支持 tool 和 execute")
            request = op
        elif t["mode"] == "code_only":
            request = dict(command="execute", payload=dict(code=f"result = call({op!r})"))
        else:
            request = dict(command="tool", payload=op)
        started = time.monotonic()
        token = deadline.set(started + t["seconds_left"])
        try:
            reply, result = policy.handle("robot", request)
        finally:
            deadline.reset(token)
        end = steps()
        if not t["step"] <= end <= t["steps_limit"]:
            raise ValueError("恢复后的实际步数无效")
        report = dict(
            phase="development",
            method=method,
            prefix_actions=t["step"] if method == "confirmed_actions" else 0,
            revised=self.revised,
            source_sha256=self.source.sha256,
            source_operation=t["operation"],
            source_env_step=t["step"],
            restored=before,
            executed=end - t["step"],
            steps_remaining=t["steps_limit"] - end,
            requests_remaining=interface.limit - policy.requests,
            operations_remaining=interface.limit - policy.used,
            seconds_remaining=max(0.0, t["seconds_left"] - (time.monotonic() - started)),
            success=reply["success"],
            result=result,
        )
        write(self.out / "replay.json", encoded(report))
        return report


def replay(args):
    source = Path(args.source)
    if _manual(source):
        from roz.runtime.segments.replay import replay as replay_program

        return replay_program(args)
    run = Branch(
        source, args.segment, args.run, settings.read(Path(args.request)) if args.request else None
    )
    module = importlib.import_module(f"roz.benchmarks.{run.source.suite}.checkpoint")
    if args.from_actions and not hasattr(module, "from_actions"):
        raise ValueError("此回合只支持从快照恢复")
    run.begin()
    run.sam3_socket = getattr(args, "sam3_socket", None)
    run.pyroki_socket = getattr(args, "pyroki_socket", None)
    if args.from_actions:
        return module.from_actions(run)
    return module.replay(run)
