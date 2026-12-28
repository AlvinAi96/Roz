"""四套环境的模型请求入口。每个基准只处理获准的命令和自身的控制协议。"""

import json
from pathlib import Path

from roz.checks.common.access import denied
from roz.checks.common.budget import guard_deadline
from roz.records.redaction import redact
from .interface import Interface, SessionTools
from .operations import MAX_CALLS, Operations, json_operation
from .protocol import ObservationImages, declaration, mode, reply, validate_mode

__all__ = [
    "Policy",
    "Interface",
    "Operations",
    "SessionTools",
    "declaration",
    "json_operation",
    "mode",
    "reply",
    "validate_mode",
]


class Policy:
    def __init__(
        self, interface, handler, root, selected=None, *, requires_image=True, before_action=None
    ):
        self.spec = interface
        self.handler = handler
        self.before_action = before_action
        self.program_limit = MAX_CALLS
        self.root = Path(root).resolve()
        self.mode = mode() if selected is None else selected
        self.tool, notes = interface.describe(self.mode)
        self.instructions = interface.profile.instructions() + "\n" + notes
        self.commands = self.tool["inputSchema"]["properties"]["command"]["enum"]
        self.closed = False
        self.observed = False
        self.requires_image = requires_image
        self.observation_images = ObservationImages(interface.no_motion)
        self.used = self.requests = 0

    def run(self, client, prompt, timeout, *, base_instructions=None):
        """从首帧开始。模型只收到同一个 robot 声明和当前会话的公开回执。"""
        budget = {} if self.spec.limit is None else {"max_tools": self.spec.limit}
        result = client.run(
            prompt,
            self.instructions if base_instructions is None else base_instructions,
            [self.tool],
            self.handle,
            timeout=timeout,
            initial_observation=True,
            **budget,
        )
        # 四套基准各自归档这份终局回执。在线请求和工具回包保持原样。
        return redact(result)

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
            print(json.dumps(redact(row), ensure_ascii=False, allow_nan=False), file=f)

    def handle(self, name, args):
        # ProductClient 的上限按外层请求计，独立于实际操作上限。
        if self.spec.limit is not None and self.requests >= self.spec.limit:
            return reply({"error": "请求次数已用尽，请直接结束"}, ok=False)
        self.requests += 1
        response, record = self._request(name, args)
        if self.spec.limit is None:
            # 按动作步数计费的环境由宿主回报真实余量，不再叠加操作次数上限。
            return response, record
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
            return reply({"closed": True}, ok=False)
        if name != "robot" or not isinstance(args, dict) or set(args) != {"command", "payload"}:
            return reply({"error": "请求不符合当前策略接口"}, ok=False)
        command, payload = args["command"], args["payload"]
        if event := denied(command, self.commands):
            return reply({"error": "INVALID_ARGUMENT", "incident": event.public()}, ok=False)
        if not isinstance(payload, dict):
            return reply({"error": "payload 必须是对象"}, ok=False)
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
        if command == "batch" and (
            set(payload) != {"calls"}
            or not isinstance(payload["calls"], list)
            or not 1 <= len(payload["calls"]) <= 6
        ):
            return reply({"error": "batch 需要 1 到 6 项只读查询"}, ok=False)
        self.record(command=command, payload=payload)
        if command == "plan":
            stages = payload.get("stages")
            if (
                set(payload) != {"stages"}
                or not isinstance(stages, list)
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
        if not self.observed and command not in ("observe", "plan", "context"):
            for rule in self.spec.profile.checks.rules:
                if rule.code == "OBSERVE_FIRST":
                    return reply(rule.event().public(), ok=False)
            return reply({"error": "先用 observe 获取首帧"}, ok=False)
        response, record = self.spec.dispatch(
            self, command, {} if command == "observe" else payload
        )
        if not response["success"]:
            return response, record
        if command == "observe":
            if self.requires_image and not any(
                item["type"] == "inputImage" for item in response["contentItems"]
            ):
                return reply({"error": "未取得当前相机图像"}, ok=False)
            self.observed = True
        return self.observation_images.filter_reply(
            self.requests, command, payload, response, record
        )
