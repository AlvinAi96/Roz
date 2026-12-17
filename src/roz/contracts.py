"""运行时、策略、工具与回放共用的数据类型。"""

import math
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_CHECKED = "NOT_CHECKED"


@dataclass
class Check:
    status: Verdict
    reason: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def json(self):
        return asdict(self)


@dataclass
class Limits:
    actions: int = 1000
    programs: int = 16
    seconds: float = 5400
    reserve: int = 50
    cost_warning_usd: float | None = None

    def __post_init__(self):
        threshold = self.cost_warning_usd
        if threshold is not None and (
            type(threshold) not in (int, float) or not math.isfinite(threshold) or threshold <= 0
        ):
            raise ValueError("费用提醒阈值必须是正的有限美元数")
        for name in ("actions", "programs", "reserve"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.actions <= 0 or not 1 <= self.programs <= 128:
            raise ValueError("actions must be positive; programs must be 1..128")
        if not 0 <= self.reserve < self.actions:
            raise ValueError("reserve must be in [0, actions)")
        if not math.isfinite(self.seconds) or not 0 < self.seconds <= 5400:
            raise ValueError("seconds must be positive and <= 5400")


def finite_vector(value, size):
    if not isinstance(value, list) or len(value) != size:
        raise ValueError(f"expected a list of {size} numbers")
    if any(
        isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
        for x in value
    ):
        raise ValueError("vector values must be finite numbers")
    return [float(x) for x in value]
