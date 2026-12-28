"""按操作计数的控制器。直调、批量查询和短程序复用同一个 invoke。"""

import base64
from dataclasses import dataclass
import hashlib
import json
import time
from typing import Callable

from roz.checks.common.access import Denied
from roz.checks.common.budget import guard_deadline
from .protocol import reply
from .program import ProgramError, run

MAX_CALLS = 6


class _Stop(Exception):
    """截断当前程序，不关闭模型回合。"""


@dataclass(frozen=True)
class Operations:
    """一次 call 对应一个控制器操作。只在这个执行器内解释短程序。"""

    prepare: Callable[[dict | list, str, str], tuple[str, dict]]
    observe: dict | list
    stop: Callable[[dict], bool]
    finish: dict | None = None
    display_fields: frozenset[str] = frozenset()
    observation_fields: frozenset[str] = frozenset()

    def execute(self, policy, command, payload):
        last = {}
        images = []
        count = 0
        goal = payload.get("goal", "") if isinstance(payload, dict) else ""

        def state_reply(data, ok=True, key=None):
            # 只省略自动附送的固定参考值。显式观察和程序主动返回的结果保留。
            omit = () if command == "observe" or key == "result" else self.observation_fields
            return reply(
                data,
                images,
                ok,
                display_fields=self.display_fields,
                state_key=key,
                omit_fields=omit,
            )

        def program_reply(data, ok=False):
            # 只处理宿主原样附回的本体状态。程序自行组装的结果即使同名也保持原精度。
            if not last:
                return reply(data, images, ok)
            key = "last" if "last" in data else "result"
            return state_reply(data, ok, key)

        def prepare(op):
            try:
                return self.prepare(op, goal if isinstance(goal, str) else "", command)
            except Denied:
                raise
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
                raise ProgramError("操作名或参数未获允许") from exc

        def invoke(op):
            nonlocal last, count
            if policy.closed or count >= policy.program_limit or policy.used >= policy.spec.limit:
                raise ProgramError("操作预算不足，停止本段")
            entry, arguments = prepare(op)
            guard_deadline()
            policy.used += 1
            count += 1
            policy.record(submitted=op)
            start = time.monotonic()
            if policy.before_action is not None:
                policy.before_action(op, policy.requests, policy.used, count, policy.mode)
                guard_deadline()
            response, _private = policy.handler(entry, arguments)
            items = response["contentItems"]
            # 只解析发给模型的 JSON，绝不把控制器私有日志交给解释器。
            last = json.loads(items[0]["text"])
            frames = [item for item in items if item["type"] == "inputImage"]
            files = []
            if frames:
                images[:] = frames
                folder = policy.root / "policy-frames"
                folder.mkdir(exist_ok=True)
                for frame in frames:
                    raw = base64.b64decode(frame["imageUrl"].split(",", 1)[1], validate=True)
                    path = folder / (hashlib.sha256(raw).hexdigest() + ".png")
                    if not path.exists():
                        path.write_bytes(raw)
                    files.append(path.name)
            policy.record(
                receipt=last, ok=response["success"], seconds=time.monotonic() - start, images=files
            )
            if last.get("closed") or last.get("message") == "Session closed. End turn.":
                policy.closed = True
            if policy.closed or not response["success"] or self.stop(last):
                raise _Stop(response["success"])
            return last

        try:
            if command == "batch":
                calls = payload.get("calls")
                if len(calls) > policy.spec.limit - policy.used:
                    raise ProgramError("可用查询次数不足")
                for op in calls:
                    prepare(op)
                return reply({"results": [invoke(op) for op in calls]}, images)
            if command == "execute":
                if set(payload) - {"goal", "code"} or not isinstance(goal, str):
                    raise ProgramError("程序只接受 goal 和 code")
                result = run(payload.get("code"), invoke)
                guard_deadline()
                data = dict(result=result, calls=count)
                if last and last != result:
                    data["last"] = last
                return program_reply(data, ok=True)
            return state_reply(invoke(payload))
        except _Stop as stopped:
            if command in ("execute", "batch"):
                return program_reply(dict(stopped=True, last=last, calls=count))
            return state_reply(last, ok=stopped.args[0])
        except Denied as exc:
            return program_reply(dict(incident=exc.event.public(), calls=count, last=last))
        except ProgramError as exc:
            return program_reply(dict(error=str(exc), calls=count, last=last))


def operation_commands(selected, batch, limit):
    commands = ["observe", "plan", "finish"]
    notes = [
        '只用 robot(command,payload)。初始 observe 随指令提供，后续观察传 {}。可选 plan 传 {"stages":[{"id":"a","goal":"..."}]}，仅记录计划。'
    ]
    if selected != "code_only":
        commands.append("tool")
        notes.append("tool 的 payload 直接传一个本基准操作对象。")
        if batch:
            commands.append("batch")
            notes.append(
                'batch 传 {"calls":[操作对象,...]}，最多 6 项，只允许 '
                + ", ".join(sorted(batch))
                + "。"
            )
    if selected != "tool_only":
        commands.append("execute")
        notes.append(
            'execute 传 {"goal":"本段目标","code":"result=call({...})"}。受限 Python，call 接收一个操作字典，返回公开字典。支持赋值、下标、if、for、range，无导入和属性访问。每段最多 6 次调用，最后赋给 result。动作失败或部分完成立即退出。只附最近一次有图的回执。'
        )
    notes.append(
        f"外层请求和内部操作分别最多 {limit} 次。计划、拒绝也占外层次数，程序按实际操作扣内部次数。"
        "需要看图判断时先返回。预留一次 finish 传 {}。若 policy_budget 提示已用尽，直接用文字结束。"
    )
    return commands, "用本轮获准的工具观察、规划和操作仿真。", "\n".join(notes)


def json_operation(profile, initial, queries, *, simultaneous=False):
    """复用原生 JSON 协议。多臂同步目标仅在适配器显式允许时可用。"""

    def prepare(op, goal, command):
        if command != "observe":
            if not isinstance(op, dict) or not op or "observe" in op:
                raise ValueError
            for key in op:
                profile.require(key)
            if command == "batch" and not op.keys() <= queries:
                raise ValueError
            if len(op) > 1 and (not simultaneous or op.keys() & (queries | {"hold"})):
                raise ValueError
        elif op != initial:
            raise ValueError
        return "robot", dict(goal=goal, program=json.dumps(op, allow_nan=False))

    return prepare
