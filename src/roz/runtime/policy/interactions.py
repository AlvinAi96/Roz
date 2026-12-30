"""只记录 Roz 与模型客户端之间的可见交互。宿主判分、检查点和内部推理不进入记录。"""

import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from roz.records.redaction import redact

_SCHEMA = "roz.interactions.v1"
_TOKEN_FIELDS = (
    "inputTokens",
    "cachedInputTokens",
    "cacheWriteInputTokens",
    "outputTokens",
    "reasoningOutputTokens",
    "totalTokens",
)


def _counts(value):
    if isinstance(value, dict):
        return {k: value[k] for k in _TOKEN_FIELDS if type(value.get(k)) is int}


class Interactions:
    """在线只记事件顺序和小段文本。模型会话返回后才脱敏、序列化并落盘。"""

    def __init__(self):
        self.initial = None
        self.events = []

    def start(self, prompt, instructions, developer, tools):
        self.initial = dict(
            prompt=prompt,
            base_instructions=instructions,
            developer_instructions=developer,
            dynamic_tools=tools,
        )

    def add(self, kind, at, **fields):
        self.events.append(dict(kind=kind, at=at, **fields))

    def usage(self, update):
        self.add(
            "usage",
            update["elapsed_s"],
            last=_counts(update["last"]),
            total=_counts(update["total"]),
        )

    def save(self, policy, result, timeout):
        if self.initial is None:
            return
        data = dict(
            schema=_SCHEMA,
            benchmark=policy.spec.profile.benchmark,
            mode=policy.mode,
            model=result.get("model"),
            reasoning_effort=result.get("reasoning_effort"),
            status=result.get("status"),
            elapsed_s=result.get("elapsed_s"),
            limits=dict(calls=policy.spec.limit, timeout_s=timeout),
            counts=dict(requests=policy.requests, operations=policy.used),
            initial=self.initial,
            events=self.events,
        )
        try:
            _write(policy.root, redact(data))
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            # 日志失败不得改变既有终局。路径、异常原文或日志内容均不进入诊断。
            logging.getLogger(__name__).warning("模型交互记录未保存（%s）", type(exc).__name__)


def _write(root, data):
    directory = root / "private"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink():
        raise ValueError("拒绝向链接目录写入记录")
    target = directory / "interactions.json"
    # 临时文件权限 0600，写完才发布。已有回合的文件不覆盖。
    with NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.flush()
        os.link(Path(stream.name), target)
