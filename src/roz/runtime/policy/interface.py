"""每套基准只注册操作格式、调用上限和可合并的查询。"""

from dataclasses import dataclass
from typing import Callable

from roz.benchmarks import Profile
from .operations import Operations, operation_commands
from .protocol import declaration, reply, validate_mode


@dataclass(frozen=True, kw_only=True)
class Interface:
    """所有操作交给同一个执行器。适配器不知道模型提交的程序源码。"""

    profile: Profile
    control: Operations
    batch: frozenset[str]
    limit: int
    no_motion: Callable[[dict], bool] | None = None

    def __post_init__(self):
        if not isinstance(self.control, Operations):
            raise TypeError("控制器必须逐项接收操作")
        if type(self.limit) is not int or self.limit < 1:
            raise ValueError("调用上限必须是正整数")
        queries = {
            name
            for group, names in self.profile.groups
            if group.split("/")[0] in ("perception", "planning", "verification")
            for name in names
        }
        if (
            not isinstance(self.batch, frozenset)
            or not self.batch <= queries & self.profile.operations
        ):
            raise ValueError("批量查询必须属于本基准的只读集合")

    def describe(self, selected):
        validate_mode(selected)
        commands, description, notes = operation_commands(selected, self.batch, self.limit)
        return declaration(commands, description), notes

    def dispatch(self, policy, command, payload):
        control = self.control
        if command == "plan":
            return reply({"stages": [s["id"] for s in payload["stages"]]})
        if command == "finish" and control.finish is None:
            policy.closed = True
            return reply({"closed": True})
        if command == "observe":
            payload = control.observe
        elif command == "finish":
            payload = control.finish
        return control.execute(policy, command, payload)
