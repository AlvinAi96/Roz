"""用于检查接口行为的轻量环境。状态按确定规则更新，不模拟物理接触。"""

import copy
import math
import random

from roz.contracts import Check, Verdict, finite_vector


class Tabletop:
    # 本地示例复用单臂操作，不参加基准计分。
    control_suite = "libero"
    name = "tabletop"

    def __init__(self, seed, horizon):
        rng = random.Random(seed)
        self.horizon = horizon
        self.state = {
            "eef": [0.0, 0.0, 0.3],
            "cube": [rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0.02],
            "closed": False,
            "attached": False,
            "steps": 0,
            "controller": [0.0, 0.0, 0.3],
        }

    def observe(self):
        return {
            **copy.deepcopy(self.state),
            "frame": "world",
            "units": "meters",
            "measurement": "synthetic ground truth",
            "backend": self.name,
            "action_dim": 4,
            "action_bounds": [[-0.03, -0.03, -0.03, -1], [0.03, 0.03, 0.03, 1]],
            "task": "lift cube above z=0.12m",
            "horizon": self.horizon,
        }

    def step(self, action):
        action = finite_vector(action, 4)
        if any(abs(x) > 0.03 for x in action[:3]) or abs(action[3]) > 1:
            raise ValueError("translation per step <= .03 m; gripper in [-1, 1]")
        if self.state["steps"] >= self.horizon:
            raise RuntimeError("environment horizon reached")
        self.state["steps"] += 1
        self.state["eef"] = [x + dx for x, dx in zip(self.state["eef"], action[:3])]
        self.state["controller"] = self.state["eef"].copy()
        if action[3] < 0:
            self.state["closed"] = self.state["attached"] = False
        elif action[3] > 0:
            self.state["closed"] = True
            if math.dist(self.state["eef"], self.state["cube"]) < 0.035:
                self.state["attached"] = True
        if self.state["attached"]:
            self.state["cube"] = self.state["eef"].copy()
        elif self.state["cube"][2] > 0.02:
            self.state["cube"][2] = 0.02
        return self.observe()

    def snapshot(self):
        return copy.deepcopy(self.state)

    def restore(self, state):
        self.state = copy.deepcopy(state)

    def check(self, predicate):
        kind = predicate.get("kind")
        if kind == "task_success":
            ok = self.state["cube"][2] > 0.12
        elif kind == "grasped":
            ok = self.state["attached"]
        elif kind == "eef_at":
            target = finite_vector(predicate["position"], 3)
            tolerance = float(predicate.get("tolerance", 0.02))
            if not math.isfinite(tolerance) or tolerance <= 0:
                raise ValueError("tolerance must be positive and finite")
            ok = math.dist(self.state["eef"], target) <= tolerance
        else:
            return Check(Verdict.UNKNOWN, "unsupported predicate", {"predicate": predicate})
        return Check(
            Verdict.PASS if ok else Verdict.FAIL, "synthetic state predicate", self.observe()
        )

    def frame(self):
        return None

    def close(self):
        pass
