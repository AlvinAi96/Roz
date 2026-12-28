"""同一份基准声明负责工具权限、调用方式和回合结束。"""

from dataclasses import dataclass
from typing import Callable

from roz.benchmarks import Profile
from .operations import Operations, operation_commands
from .protocol import declaration, reply, validate_mode


@dataclass(frozen=True, kw_only=True)
class SessionTools:
    """本地宿主提供的工具授权与会话服务。程序的估步和令牌由宿主检查。"""

    commands: Callable[[str, frozenset[str]], tuple[list[str], str, str]]
    enabled_tools: Callable[[dict], set[str]]
    session_tools: Callable[..., set[str]]
    preflight: Callable[[bool, str], object | None]
    run_session: Callable[..., dict]


@dataclass(frozen=True, kw_only=True)
class Interface:
    """每套基准注册一份。控制器按操作计数，完整程序也可交给本地宿主按动作步数结算。"""

    profile: Profile
    control: Operations | SessionTools
    batch: frozenset[str]
    limit: int | None = None
    no_motion: Callable[[dict], bool] | None = None

    def __post_init__(self):
        if isinstance(self.control, Operations):
            if type(self.limit) is not int or self.limit < 1:
                raise ValueError("逐项执行需要正整数调用上限")
        elif not self.uses_segments or self.limit is not None:
            raise ValueError("本地程序由宿主按实际步数结算")
        queries = {
            name
            for group, names in self.profile.groups
            if group.split("/")[0] in ("perception", "planning", "verification")
            for name in names
        }
        if not isinstance(self.batch, frozenset) or not self.batch <= queries:
            raise ValueError("批量查询必须属于本基准的只读集合")

    @property
    def uses_segments(self):
        return isinstance(self.control, SessionTools)

    @property
    def default_operations(self):
        if self.uses_segments:
            return self.control.session_tools({}, vla=False, learned=False)
        return self.profile.operations

    def describe(self, selected):
        validate_mode(selected)
        if self.uses_segments:
            commands, description, notes = self.control.commands(selected, self.batch)
        else:
            commands, description, notes = operation_commands(selected, self.batch, self.limit)
        return declaration(commands, description), notes

    def dispatch(self, policy, command, payload):
        """只接收 Policy 已检查的请求。宿主与控制器都用两个参数接收调用。"""
        control = self.control
        if self.uses_segments:
            response, record = policy.handler(command, payload)
            if command == "finish" and response["success"]:
                policy.closed = True
            return response, record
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
