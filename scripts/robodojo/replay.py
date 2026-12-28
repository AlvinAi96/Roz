"""单独的调试宿主。复用 X5 仿真循环和策略参数检查，不打开网络或模型会话。"""

import json
import os
from pathlib import Path
import runpy
from unittest.mock import patch

from roz.benchmarks.robodojo.adapter import INTERFACE
from roz.benchmarks.robodojo.checkpoint import recorded_view, restore
from roz.benchmarks.robodojo.joint.deploy import _run
from roz.benchmarks.robodojo.joint.motion import Motion
from roz.benchmarks.robodojo.joint.planner import Planner, measured_state
from roz.runtime.checkpoint.branch import Branch


class LocalClient:
    """只接受原生评测循环中约定的五种消息，绝不连接远程策略。"""

    def __init__(self, *args, **kwargs):
        self.planner = None

    def call(self, func_name, obs=None):
        if func_name == "reset":
            return
        if func_name == "update_obs":
            return self.planner.update_obs(obs)
        if func_name == "update_preview":
            return self.planner.update_preview(obs)
        if func_name == "get_action":
            return self.planner.get_action()
        if func_name == "trial_end":
            return self.planner.on_trial_end({})
        raise ValueError("未知宿主消息")

    def close(self):
        pass


class DebugPlanner(Planner):
    def __init__(self, branch, steps, method):
        super().__init__("", branch.out)
        self.branch = branch
        self.steps = steps
        self.method = method
        self.error = None

    def update_obs(self, obs):
        if self.thread is None:
            from PIL import Image

            # 首次测量沿用原图。保留重新渲染的画面，方便检查同步和重建误差。
            # 从动作重建时，物体形状可能有差异，使用本次实拍。
            for camera, frame in obs["vision"].items():
                Image.fromarray(frame["color"]).save(self.root / f"rendered-{camera}.png")
            if self.method == "checkpoint":
                obs = dict(obs, vision=recorded_view(self.branch))
        super().update_obs(obs)

    def _run(self):
        try:
            # 读取已复原的三路画面，不推进行动或再次调用在线模型。
            _, state = self._handle("robot", dict(goal="恢复", program="[]"))
            self.index = self.branch.state["frame"]
            self.home = measured_state(self.branch.state["initial"])
            self.feedback = self.branch.state["report"]
            state.update(frame=self.index, home=self.home, feedback=self.feedback)
            self.branch.run(INTERFACE, self._handle, self.steps, before=state, method=self.method)
        except Exception as exc:
            self.error = exc
        finally:
            self.actions.put({"finish": True})


def debug_episode(TASK_ENV, model_client):
    env = TASK_ENV
    if env.num_envs != 1 or not isinstance(model_client, LocalClient):
        raise ValueError("恢复只允许单个隔离场景")
    env.action_type = "joint"
    motion = Motion(env)
    with patch.object(env, "is_episode_end", lambda: env.take_action_cnt[0] >= env.step_lim):
        restore(motion, branch, ticket["method"])
        planner = DebugPlanner(branch, lambda: int(env.take_action_cnt[0]), ticket["method"])
        model_client.planner = planner
        _run(env, model_client, motion=motion)
        if planner.error is not None:
            raise planner.error


if __name__ == "__main__":
    root = Path(os.environ["ROZ_DOJO_EPISODE_DIR"])
    ticket = json.loads((root / "request.json").read_bytes())
    branch = Branch(ticket["source"], ticket["operation"], root / "control", ticket["request"])
    if branch.source.sha256 != ticket["sha256"] or branch.source.suite != "robodojo":
        raise ValueError("原回合与调试请求不符")
    branch.begin()
    os.environ["ROZ_DOJO_EPISODE_DIR"] = str(branch.out)
    with (
        patch("client_server.ws.model_client.WsModelClient", LocalClient),
        patch("XPolicyLab.policy.RozJoint.deploy.eval_one_episode", debug_episode),
    ):
        runpy.run_path(str(Path(__file__).with_name("guard.py")), run_name="__main__")
