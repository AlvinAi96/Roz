"""适配器提供本地规则和输入源。配置只能选择已实现的检查。"""

from dataclasses import dataclass

from .common.access import AccessConflict, CONFLICT, DENIED
from .common.budget import DEADLINE, TOO_LONG
from .common.model_stream import LOST
from .schema import Rule

COMMON = (DENIED, CONFLICT, TOO_LONG, DEADLINE, LOST)
COMMON_SOURCES = frozenset(
    {
        "allowed",
        "requested",
        "authorization",
        "seconds_remaining",
        "terminal_received",
        "call_id",
        "receipt",
    }
)


@dataclass(frozen=True)
class Checks:
    rules: tuple[Rule, ...]
    diagnostics: frozenset[str]
    unavailable: frozenset[str]

    def active(self, enabled, stage=None):
        return tuple(
            rule
            for rule in self.rules
            if (stage is None or stage == rule.stage)
            and (not rule.operations or rule.operations.intersection(enabled))
        )

    def hints(self, enabled):
        for rule in self.active(enabled):
            if rule.hint:
                yield f"{rule.code} ({rule.action}) {rule.hint}"
        if self.unavailable:
            yield "部分可选诊断缺少实现，已移除。"


def bind(required, private, sources, diagnostics, supported):
    # 仅可预知整段步数的接口绑定整段预检。
    rules = tuple(rule for rule in COMMON if rule != TOO_LONG or "steps" in sources) + tuple(
        private
    )
    codes = {rule.code for rule in rules}
    if (
        len(codes) != len(rules)
        or not isinstance(required, list)
        or not all(isinstance(code, str) for code in required)
        or len(required) != len(codes)
        or set(required) != codes
    ):
        raise AccessConflict("必需检查缺失、重复或不属于当前适配器")
    missing = {key for rule in rules for key in rule.inputs} - COMMON_SOURCES - set(sources)
    if missing:
        raise AccessConflict(f"检查输入源缺失 {sorted(missing)}")
    optional = frozenset(diagnostics)
    return Checks(rules, optional.intersection(supported), optional.difference(supported))
