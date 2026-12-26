"""模型命令、可见回执和相邻观测的去重规则。"""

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

    def update(self, fingerprints=None, *, resend=False):
        duplicate = bool(fingerprints) and self.last == fingerprints
        self.last = fingerprints
        if duplicate and not resend:
            return {
                "images_unchanged": True,
                "hint": '沿用上一帧。如上一帧未显示，observe 可传 {"resend":true} 补发。',
            }
        return {}
