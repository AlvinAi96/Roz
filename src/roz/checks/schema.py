"""规则只判定事件。现场调用者负责拒绝、停止或记录，不在此处控制机器人。"""

from dataclasses import dataclass
from enum import Enum
import re


class Disposition(str, Enum):
    PAUSE = "立即暂停任务"
    CONTINUE = "不阻塞任务"


@dataclass(frozen=True)
class Rule:
    code: str
    stage: str
    target: str
    inputs: tuple[str, ...]
    criterion: str
    action: str
    disposition: Disposition
    hint: str = ""
    fields: tuple[str, ...] = ()
    operations: frozenset[str] = frozenset()

    def __post_init__(self):
        if not re.fullmatch("[A-Z][A-Z0-9_]*", self.code) or not isinstance(
            self.disposition, Disposition
        ):
            raise ValueError("事件码或任务处置无效")
        if not self.inputs or set(self.fields) & {"code", "next", "action", "disposition"}:
            raise ValueError("缺少输入或试图覆盖事件字段")
        if self.disposition == Disposition.PAUSE and (self.hint or self.fields):
            raise ValueError("暂停事件仅交宿主")

    def event(self, **evidence):
        if not set(self.fields) <= evidence.keys():
            raise ValueError("缺少回执字段")
        return Event(self, evidence)


@dataclass(frozen=True)
class Event:
    rule: Rule
    evidence: dict

    def public(self):
        """只选声明允许的字段。不能把原始请求、场景判据或异常文本并入模型回执。"""
        if not self.rule.hint:
            return None
        return dict(
            code=self.rule.code,
            action=self.rule.action,
            next=self.rule.hint,
            **{k: self.evidence[k] for k in self.rule.fields},
        )

    def host(self):
        return dict(
            code=self.rule.code,
            action=self.rule.action,
            disposition=self.rule.disposition.value,
            evidence=self.evidence,
        )


class Paused(RuntimeError):
    def __init__(self, event):
        if event.rule.disposition != Disposition.PAUSE:
            raise ValueError("该事件不暂停任务")
        self.event = event
        super().__init__(event.rule.code)
