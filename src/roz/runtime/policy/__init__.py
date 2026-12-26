"""统一模型请求。适配器仍负责真实的动作、观测、预算与终局。"""

from dataclasses import dataclass
from typing import Callable
from roz.benchmarks import Profile
from roz import settings
import base64
import hashlib
import json
import os
from pathlib import Path
import time

from roz.checks.common.access import Denied
from roz.checks.common.budget import guard_deadline
from .program import ProgramError, run


def mode():
    return validate_mode(os.environ.get("ROZ_POLICY_MODE", settings.policy()["mode"]))


def validate_mode(value):
    if value not in ("hybrid", "tool_only", "code_only"):
        raise ValueError("未知策略模式")
    return value


def declaration(commands, description):
    return dict(
        type="function",
        name="robot",
        description=description,
        inputSchema=dict(
            type="object",
            properties=dict(
                command=dict(type="string", enum=list(commands)), payload=dict(type="object")
            ),
            required=["command", "payload"],
            additionalProperties=False,
        ),
    )


@dataclass(frozen=True)
class Interface:
    """prepare 只校验、转换参数。stop 仅使用模型可见的回执。"""

    profile: Profile
    prepare: Callable[[dict | list, str, str], tuple[str, dict]]
    observe: dict | list
    batch: frozenset[str]
    stop: Callable[[dict], bool]
    limit: int
    finish: dict | None = None
    display_fields: frozenset[str] = frozenset()

    def __post_init__(self):
        queries = {
            name
            for group, names in self.profile.groups
            if group.split("/")[0] in ("perception", "planning", "verification")
            for name in names
        }
        if not self.batch <= queries:
            raise ValueError("批量查询必须属于本基准的只读集合")

    def describe(self, selected):
        validate_mode(selected)
        commands = ["observe", "plan", "finish"]
        notes = [
            '只用 robot(command,payload)。首帧只调一次 observe，传 {}。可选 plan 传 {"stages":[{"id":"a","goal":"..."}]}，仅记录计划。'
        ]
        if selected != "code_only":
            commands.append("tool")
            notes.append("tool 的 payload 直接传一个本基准操作对象。")
            if self.batch:
                commands.append("batch")
                notes.append(
                    'batch 传 {"calls":[操作对象,...]}，最多 6 项，只允许 '
                    + ", ".join(sorted(self.batch))
                    + "。"
                )
        if selected != "tool_only":
            commands.append("execute")
            notes.append(
                'execute 传 {"goal":"本段目标","code":"result=call({...})"}。受限 Python，call 接收一个操作字典，返回公开字典。支持赋值、下标、if、for、range，无导入和属性访问。每段最多 6 次调用，最后赋给 result。动作失败或部分完成立即退出。只附最近一次有图的回执。'
            )
        notes.append(
            f"外层请求和内部操作分别最多 {self.limit} 次。计划、拒绝也占外层次数，程序按实际操作扣内部次数。"
            "需要看图判断时先返回。预留一次 finish 传 {}。若 policy_budget 提示已用尽，直接用文字结束。"
        )
        return declaration(commands, "用本轮获准的工具观察、规划和操作仿真。"), "\n".join(notes)


class _Stop(Exception):
    """截断当前程序，不关闭模型回合。"""


def _display(value):
    """只缩短适配器指定的本体读数，不改变程序数值、动作目标和离线记录。"""
    if isinstance(value, dict):
        return {k: _display(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_display(v) for v in value]
    if isinstance(value, float):
        return round(value, 6)
    return value


def reply(data, images=(), ok=True, *, display_fields=(), state_key=None):
    visible = data
    if display_fields:
        state = data if state_key is None else data[state_key]
        shown = {k: _display(v) if k in display_fields else v for k, v in state.items()}
        visible = shown if state_key is None else {**data, state_key: shown}
    item = dict(
        type="inputText",
        text=json.dumps(visible, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    )
    return dict(success=ok, contentItems=[item, *images]), data


class ObservationImages:
    """只合并连续观察的相同画面。每次都返回最新数值，缺图时可显式补发。"""

    def __init__(self):
        self.last = None
        self.omitted = False

    def update(self, fingerprints=None, *, resend=False):
        duplicate = bool(fingerprints) and self.last == fingerprints
        self.last = fingerprints
        self.omitted = duplicate and not (resend and self.omitted)
        if self.omitted:
            return {
                "images_unchanged": True,
                "hint": '沿用上一帧。如上一帧未显示，observe 可传 {"resend":true} 补发。',
            }
        return {}


class Policy:
    def __init__(self, interface, handler, root, selected=None):
        self.spec = interface
        self.handler = handler
        self.root = Path(root)
        self.mode = mode() if selected is None else selected
        self.tool, notes = interface.describe(self.mode)
        self.instructions = interface.profile.instructions() + "\n" + notes
        self.commands = self.tool["inputSchema"]["properties"]["command"]["enum"]
        self.closed = False
        self.observed = False
        self.observation_images = ObservationImages()
        self.used = self.requests = 0

    def record(self, **event):
        # 请求与回执分开写入，断线后能区分已提交和已确认。文件只供宿主离线复核。
        row = dict(
            benchmark=self.spec.profile.benchmark,
            request=self.requests,
            mode=self.mode,
            operation=self.used,
            **event,
        )
        with (self.root / "policy-events.jsonl").open("a", encoding="utf-8") as f:
            print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=f)

    def handle(self, name, args):
        # ProductClient 的上限按外层请求计，独立于实际操作上限。
        if self.requests >= self.spec.limit:
            return reply({"error": "请求次数已用尽，请直接结束"}, ok=False)
        self.requests += 1
        response, record = self._request(name, args)
        requests = self.spec.limit - self.requests
        operations = self.spec.limit - self.used
        # 临近上限或外层先耗尽时，分开显示两种余量，不覆盖控制器的剩余步数。
        if not self.closed and (min(requests, operations) <= 6 or requests < operations):
            budget = dict(requests_left=requests, operations_left=operations)
            if not requests or not operations:
                budget["hint"] = "次数已用尽，请直接说明结果和不确定性，不再调用工具。"
            elif min(requests, operations) == 1:
                budget["hint"] = "只剩一次，请用 finish 或直接结束。"
            item = response["contentItems"][0]
            visible = json.loads(item["text"])
            item["text"] = json.dumps(
                {**visible, "policy_budget": budget}, ensure_ascii=False, separators=(",", ":")
            )
            record = {**record, "policy_budget": budget}
        return response, record

    def _request(self, name, args):
        if self.closed:
            return reply({"closed": True})
        if (
            name != "robot"
            or not isinstance(args, dict)
            or set(args) != {"command", "payload"}
            or args["command"] not in self.commands
            or not isinstance(args["payload"], dict)
        ):
            return reply({"error": "请求不符合当前策略接口"}, ok=False)
        command, payload = args["command"], args["payload"]
        guard_deadline()
        try:
            if len(json.dumps(payload, allow_nan=False)) > 128000:
                raise ValueError
        except (ValueError, TypeError, RecursionError):
            return reply({"error": "请求过大或数值不合规"}, ok=False)
        if command == "finish" and payload:
            return reply({"error": "finish 仅接受空对象"}, ok=False)
        if (
            command == "observe"
            and payload
            and (set(payload) != {"resend"} or type(payload["resend"]) is not bool)
        ):
            return reply({"error": "observe 只接受可选布尔字段 resend"}, ok=False)
        self.record(command=command, payload=payload)
        if command == "plan":
            stages = payload.get("stages")
            if (
                not isinstance(stages, list)
                or not stages
                or len(stages) > 32
                or not all(
                    isinstance(s, dict)
                    and all(isinstance(s.get(k), str) and s[k].strip() for k in ("id", "goal"))
                    for s in stages
                )
                or len({s["id"] for s in stages}) != len(stages)
            ):
                return reply({"error": "计划需要唯一阶段 id 和 goal"}, ok=False)
            return reply({"stages": [s["id"] for s in stages]})
        if not self.observed and command != "observe":
            for rule in self.spec.profile.checks.rules:
                if rule.code == "OBSERVE_FIRST":
                    return reply(rule.event().public(), ok=False)
            return reply({"error": "先用 observe 获取首帧"}, ok=False)
        if command == "finish" and self.spec.finish is None:
            self.closed = True
            return reply({"closed": True})
        if command == "observe":
            operation = self.spec.observe
        elif command == "finish":
            operation = self.spec.finish
        else:
            operation = payload
        return self.dispatch(command, operation, resend=payload.get("resend", False))

    def dispatch(self, command, payload, *, resend=False):
        last = {}
        images = []
        count = 0
        goal = payload.get("goal", "") if isinstance(payload, dict) else ""

        def program_reply(data, ok=False):
            # 只处理宿主原样附回的本体状态。程序自行组装的结果即使同名也保持原精度。
            if not last:
                return reply(data, images, ok)
            key = "last" if "last" in data else "result"
            return reply(data, images, ok, display_fields=self.spec.display_fields, state_key=key)

        def prepare(op):
            try:
                return self.spec.prepare(op, goal if isinstance(goal, str) else "", command)
            except Denied:
                raise
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
                raise ProgramError("操作名或参数未获允许") from exc

        def invoke(op):
            nonlocal last, count
            if self.closed or count >= 6 or self.used >= self.spec.limit:
                raise ProgramError("操作预算不足，停止本段")
            entry, arguments = prepare(op)
            guard_deadline()
            self.used += 1
            count += 1
            self.record(submitted=op)
            start = time.monotonic()
            response, _private = self.handler(entry, arguments)
            items = response["contentItems"]
            # 只解析发给模型的 JSON，绝不把控制器私有日志交给解释器。
            last = json.loads(items[0]["text"])
            frames = [item for item in items if item["type"] == "inputImage"]
            files = []
            if frames:
                images[:] = frames
                if response["success"] and command == "observe":
                    self.observed = True
                folder = self.root / "policy-frames"
                folder.mkdir(exist_ok=True)
                for frame in frames:
                    raw = base64.b64decode(frame["imageUrl"].split(",", 1)[1], validate=True)
                    path = folder / (hashlib.sha256(raw).hexdigest() + ".png")
                    if not path.exists():
                        path.write_bytes(raw)
                    files.append(path.name)
            # 只有连续的显式观察可省图。仍读取并保存每帧，动作、错误和程序回执照常附图。
            current = files if command == "observe" and response["success"] and files else None
            if notice := self.observation_images.update(current, resend=resend):
                images.clear()
                last.update(notice)
            self.record(
                receipt=last, ok=response["success"], seconds=time.monotonic() - start, images=files
            )
            if last.get("closed") or last.get("message") == "Session closed. End turn.":
                self.closed = True
            if self.closed or not response["success"] or self.spec.stop(last):
                raise _Stop(response["success"])
            return last

        try:
            if command == "batch":
                calls = payload.get("calls")
                if (
                    set(payload) != {"calls"}
                    or not isinstance(calls, list)
                    or not 1 <= len(calls) <= min(6, self.spec.limit - self.used)
                ):
                    raise ProgramError("需要 1 到 6 项可用查询")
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
            return reply(invoke(payload), images, display_fields=self.spec.display_fields)
        except _Stop as stopped:
            if command in ("execute", "batch"):
                return program_reply(dict(stopped=True, last=last, calls=count))
            return reply(last, images, ok=stopped.args[0], display_fields=self.spec.display_fields)
        except Denied as exc:
            return program_reply(dict(incident=exc.event.public(), calls=count, last=last))
        except ProgramError as exc:
            return program_reply(dict(error=str(exc), calls=count, last=last))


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
