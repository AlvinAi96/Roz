"""模型命令、可见回执和相邻观测的去重规则。"""

import hashlib
import json
import os

from roz import settings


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


def _display(value):
    """只缩短适配器指定的本体读数，不改变程序数值、动作目标和离线记录。"""
    if isinstance(value, dict):
        return {k: _display(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_display(v) for v in value]
    if isinstance(value, float):
        return round(value, 6)
    return value


def reply(data, images=(), ok=True, *, display_fields=(), state_key=None, omit_fields=()):
    visible = data
    if display_fields or omit_fields:
        state = data if state_key is None else data[state_key]
        shown = {
            k: _display(v) if k in display_fields else v
            for k, v in state.items()
            if k not in omit_fields
        }
        visible = shown if state_key is None else {**data, state_key: shown}
    item = dict(
        type="inputText",
        text=json.dumps(visible, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    )
    return dict(success=ok, contentItems=[item, *images]), data


class ObservationImages:
    """只在相邻回包间比较同序整组图片。状态、预算和执行反馈始终用本次读数。"""

    def __init__(self, no_motion=None):
        self.no_motion = no_motion
        self.last = (None, None, ())

    def filter_reply(self, request, command, payload, response, record):
        if command != "observe" and not (command == "tool" and self.no_motion):
            return response, record
        items = response["contentItems"]
        images = tuple(
            hashlib.sha256(item["imageUrl"].encode("ascii")).digest()
            for item in items
            if item["type"] == "inputImage"
        )
        index, kind, previous = self.last
        self.last = request, command, images
        # 跳过的请求（含报错、程序和无图查询）都切断相邻关系。
        if not images or index != request - 1 or previous != images:
            return response, record
        visible = json.loads(items[0]["text"])
        if command == "observe":
            if kind != "observe" or payload.get("resend"):
                return response, record
        elif not self.no_motion(visible):
            return response, record
        notice = {
            "images_unchanged": True,
            "hint": '沿用上一帧。如上一帧未显示，observe 可传 {"resend":true} 补发。',
        }
        response, _ = reply({**visible, **notice})
        record = {k: v for k, v in record.items() if k != "inline_image"}
        return response, {**record, **notice}
