"""双臂回合内的结束复核与独立持物收回。只依赖本体和公开的工具回执。"""

from roz.tools.action.multi.transport import carry as carry, deposit as deposit
from roz.tools.verification.common.alignment import alignment as alignment

REVIEW = (
    "Check the requested final state against the current image. Select the applicable next action. "
    "Free pickup still held near pickup area or midline: use carry on the verified load. "
    "Relocation still in hand: deposit at a clear supported destination. "
    "Directed interaction uncertain: check the working axis with alignment and adjust. "
    "Never release unsupported loads or repeat a completed action. If verified or unsafe, finish."
)


class Review:
    """复核本身不发动作。一次复核占一次正常调用，再次结束立即封存。"""

    def __init__(self, control):
        self.home = control.state()
        self.used = False
        self.blocked = 0

    def before_finish(self, control, remaining):
        if (
            self.used
            or remaining < 1
            or not any(g < 0.5 for g in control.grips().values())
        ):
            return False
        self.used = True
        return True

    def feedback(self, info):
        if info.get("tracking_stop") or "rejected" in info:
            self.blocked += 1
            if self.blocked >= 2:
                info["replan"] = (
                    "Repeated motion failure. Use actual TCP, back out along a clear "
                    "approach, reobserve and preview a distinct grip, tilt or arm. "
                    "Consider a reachable handover. Do not repeat a blocked descent."
                )
        elif "feedback" in info:
            self.blocked = 0
