"""单题在线策略。独立模型会话与仿真通过逐段请求和观测同步。"""

from roz.benchmarks.robodojo.adapter import INTERFACE, LIMITS, parse_program
from roz.settings import model_config
from roz.runtime.policy import Policy, reply
from roz.runtime.checkpoint.record import recording
from roz.runtime.policy.images import inline_png
import json
import queue
import threading
import time
from pathlib import Path

from PIL import Image

from roz.agent.provider import ProductClient
from roz.records.redaction import redact
from .base import CAMERAS, public_observation
from .motion import CAP, parse
from roz.checks.common.access import Denied
from roz.checks.common.budget import check_steps, guard_deadline
from roz.robots.x5 import flange, shift
from .geometry import measure

MODEL = model_config()


def measured_state(state):
    """以夹持中心表示两臂读数。回到初态和恢复调试共用这一坐标约定。"""
    return {k: shift(v) if k.endswith("_pose") else v.tolist() for k, v in state.items()}


class MeteredClient(ProductClient):
    """保留逐次用量以便和最终累计回执对账。"""

    def read(self, deadline):
        event = super().read(deadline)
        if event.get("method") in (
            "error",
            "turn/completed",
            "item/tool/call",
            "thread/tokenUsage/updated",
        ):
            print(time.ctime(), event["method"], flush=True)
        if event.get("method") == "error":
            from roz.agent.provider import describe_turn_error

            params = event.get("params", {})
            print(
                "provider",
                describe_turn_error(params.get("error")),
                "retry",
                params.get("willRetry"),
                flush=True,
            )
        if event.get("method") == "thread/tokenUsage/updated":
            usage = event["params"]["tokenUsage"]
            with self.log.open("a") as f:
                print(json.dumps(redact(usage)), file=f)
        return event


class Planner:
    def __init__(self, instruction, root):
        self.root = Path(root)
        self.instruction = instruction
        self.frames, self.actions = queue.Queue(), queue.Queue()
        self.thread = None
        self.closed = threading.Event()
        self.cancel = threading.Event()
        self.dispatch_lock = threading.Lock()
        self.index = 0

    def reset(self):
        if self.thread is not None:
            raise RuntimeError("不允许重启策略")

    def update_obs(self, obs):
        self.frames.put(
            dict(
                **public_observation(obs),
                feedback=obs["feedback"],
                fingers=obs["fingers"],
                cal=obs["cal"],
                remaining=obs["remaining"],
            )
        )
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def get_action(self):
        try:
            actions = self.actions.get(timeout=LIMITS["action_wait"])
        except queue.Empty as exc:
            # 宿主不会再取动作。立即中止等待并保留回执，禁止迟到动作入队。
            self.abort()
            (self.root / "action.timeout").touch()
            raise TimeoutError(f"等待模型动作超过 {LIMITS['action_wait']} 秒") from exc
        if self.cancel.is_set() or not actions:
            raise RuntimeError("策略已停止，无可执行动作")
        return actions

    def update_preview(self, paths):
        from roz.tools.planning.multi.preview import public_steps

        self.frames.put({"paths": [public_steps(item) for item in paths]})

    def abort(self):
        """仅异常退出使用。正常结束仍允许模型收到 closed 并封存。"""
        with self.dispatch_lock:
            if self.cancel.is_set():
                return
            self.closed.set()
            self.cancel.set()
            self.frames.put(None)
            self.actions.put(None)

    def on_trial_end(self, _):
        with self.dispatch_lock:
            self.closed.set()
            self.frames.put(None)
        if self.thread:
            self.thread.join(timeout=90)
            if self.thread.is_alive():
                raise TimeoutError("策略未封存")

    def _run(self):
        session = Policy(INTERFACE, self._handle, self.root)
        client = MeteredClient(model_config=MODEL)
        client.cancel_event = self.cancel
        client.log = self.root / "usage.jsonl"
        result = {"status": "interrupted"}
        try:
            client.open()
            with recording(
                self.root, INTERFACE, dict(task=self.root.name, seed=0), LIMITS["seconds"]
            ) as before:
                session.before_action = before
                result = session.run(client, self.instruction, timeout=LIMITS["seconds"])
        finally:
            # 只有已执行过动作且模型正常收尾时，才允许宿主执行终局检查。
            normal = (
                result.get("status") == "completed"
                and not result.get("protocol_violation")
                and not result.get("error")
                and not result.get("provider_error")
                and self.index >= 2
                and not self.closed.is_set()
            )
            self.actions.put({"finish": True} if normal else None)
            if self.cancel.is_set():
                result["status"] = "interrupted"
            result["policy_mode"] = session.mode
            (self.root / "receipt.json").write_text(json.dumps(result, ensure_ascii=False))
            client.close()

    def _handle(self, name, args):
        if self.closed.is_set():
            return reply({"closed": True})
        try:
            program = parse_program(name, args)
            if not self.index and program != []:
                raise ValueError("先用 [] 观察")
            if program != []:
                if isinstance(program, dict) and set(program) == {"measure"}:
                    return reply(
                        dict(frame=self.index, measurements=measure(self.cal, program["measure"]))
                    )
                if set(program) == {"hold"} and type(program["hold"]) is int:
                    if event := check_steps(program["hold"], min(CAP, self.remaining)):
                        return reply(event.public(), ok=False)
                preview = "preview" in program
                if preview:
                    actions = {"preview": [flange(parse(c)) for c in program["preview"]]}
                else:
                    actions = flange(parse(program))
                # 解析期间也可能收到取消。把最后一次复核、记账和入队与关闭互斥。
                with self.dispatch_lock:
                    if self.closed.is_set():
                        return reply({"closed": True})
                    guard_deadline()
                    if not preview:
                        with (self.root / "segments.jsonl").open("a") as f:
                            print(
                                json.dumps(
                                    dict(
                                        frame=self.index, goal=redact(args["goal"]), actions=actions
                                    )
                                ),
                                file=f,
                            )
                    self.actions.put(actions)
        except Denied as error:
            return reply(error.event.public(), ok=False)
        except (ValueError, TypeError, KeyError, OverflowError):
            return reply({"error": "程序校验失败，未执行"}, ok=False)
        if not self.index or program != []:
            try:
                obs = self.frames.get(timeout=LIMITS["frame_wait"])
            except queue.Empty as exc:
                self.abort()
                (self.root / "frame.timeout").touch()
                raise TimeoutError(f"等待仿真观测超过 {LIMITS['frame_wait']} 秒") from exc
            if obs is None:
                return reply({"closed": True})
            if "preview" in program:
                return reply(dict(frame=self.index, remaining=self.remaining, paths=obs["paths"]))
            self.index += 1
            self.feedback = obs["feedback"]
            self.fingers = obs["fingers"]
            self.cal = obs["cal"]
            self.remaining = obs["remaining"]
            self.state = measured_state(obs["state"])
            if self.index == 1:
                self.home = self.state
            with (self.root / "cal.jsonl").open("a") as f:
                print(json.dumps(self.cal), file=f)
            # 重看和补发仅复用当前帧。新观测到达后整组替换，存档不是在线输入。
            self.images = [
                inline_png(
                    Image.fromarray(obs["vision"][cam]["color"]),
                    self.root / f"{self.index}-{cam}.png",
                )
                for cam in CAMERAS
            ]
        return reply(
            dict(
                frame=self.index,
                home=self.home,
                remaining=self.remaining,
                state=self.state,
                feedback=self.feedback,
                fingers_m=self.fingers,
            ),
            self.images,
        )
