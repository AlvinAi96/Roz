"""整轮任务共用一份账单。预算独立于仿真状态，恢复时不会回滚。"""

import time
from dataclasses import dataclass

from roz.contracts import Limits


class BudgetExceeded(RuntimeError):
    """硬上限或任务生命周期阻止继续执行。"""


@dataclass
class Budget:
    limits: Limits
    started: float
    actions: int = 0
    programs: int = 0
    actions_confirmed: int = 0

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
        if budget["seconds_remaining"] <= 0:
            raise BudgetExceeded("wall-clock budget exhausted")
        available = budget["actions_remaining"] - (self.limits.reserve if reserve else 0)
        if steps > 0 and steps > available:
            raise BudgetExceeded(f"need {steps} actions; available {available} after reserve")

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
