"""整轮任务共用一份账单。预算独立于仿真状态，恢复时不会回滚。"""

import time
from dataclasses import dataclass

from roz.contracts import Limits
from roz.checks.common.budget import check_steps, check_time


class BudgetExceeded(RuntimeError):
    """硬上限或任务生命周期阻止继续执行。"""

    def __init__(self, message, *, event=None):
        self.event = event
        super().__init__(message)


@dataclass
class Budget:
    limits: Limits
    started: float
    actions: int = 0
    programs: int = 0
    actions_confirmed: int = 0

    def resume_before_program(self, saved, number):
        """仅在空白调试会话中继承原段之前的消耗。原记录在段号分配后记账。"""
        if self.actions or self.programs or self.actions_confirmed:
            raise ValueError("只能给新会话设置起始预算")
        used = saved["actions_used"]
        left = saved["seconds_remaining"]
        if (
            type(used) is not int
            or not 0 <= used <= self.limits.actions
            or saved["actions_confirmed"] != used
            or saved["actions_unconfirmed"] != 0
            or saved["actions_remaining"] != self.limits.actions - used
            or saved["reserve"] != self.limits.reserve
            or type(number) is not int
            or not 1 <= number <= self.limits.programs
            or saved["programs_used"] != number
            or saved["programs_remaining"] != self.limits.programs - number
            or type(left) not in (float, int)
            or not 0 < left <= self.limits.seconds
        ):
            raise ValueError("原程序段的已用预算无法核对")
        self.actions = self.actions_confirmed = used
        self.programs = number - 1
        self.started = time.monotonic() - (self.limits.seconds - left)

    def snapshot(self):
        """区分已提交与已确认动作，超时后剩余时间下限为零。"""
        remaining = max(0.0, self.limits.seconds - (time.monotonic() - self.started))
        return {
            "actions_used": self.actions,
            "actions_remaining": self.limits.actions - self.actions,
            "actions_confirmed": self.actions_confirmed,
            "actions_unconfirmed": self.actions - self.actions_confirmed,
            "reserve": self.limits.reserve,
            "programs_used": self.programs,
            "programs_remaining": self.limits.programs - self.programs,
            "seconds_remaining": remaining,
            "wrap_up": remaining < self.limits.seconds / 4,
        }

    def require(self, steps=0, reserve=True):
        """整段先估算，发出每一步前再次检查。"""
        budget = self.snapshot()
        if event := check_time(budget["seconds_remaining"]):
            raise BudgetExceeded("wall-clock budget exhausted", event=event)
        if event := check_steps(
            steps, budget["actions_remaining"], self.limits.reserve if reserve else 0
        ):
            available = event.evidence["available_steps"]
            raise BudgetExceeded(
                f"need {steps} actions; available {available} after reserve", event=event
            )

    def debit_action(self, *, use_reserve=False):
        """派发前先计费。原生调用失败时无法排除环境已推进。"""
        self.require(1, reserve=not use_reserve)
        self.actions += 1

    def confirm_action(self):
        """只有环境返回后才确认一步。"""
        if self.actions_confirmed >= self.actions:
            raise RuntimeError("no pending action")
        self.actions_confirmed += 1

    def require_program(self):
        """在检查前置条件前拦下超额程序。"""
        if self.programs >= self.limits.programs:
            raise BudgetExceeded("program budget exhausted")

    def start_program(self):
        """通过前置检查后领取编号，脚本失败也保留开销。"""
        self.require()
        self.require_program()
        self.programs += 1
        return self.programs
