"""单回合的传感器请求和双臂控制。终局判定由评测入口单独执行。"""

import json
from copy import copy

from PIL import Image

from roz.checks.common.access import Denied
from roz.checks.common.budget import check_steps, guard_deadline
from roz.records.redaction import redact
from roz.runtime.policy.images import inline_png
from roz.tools.perception.common.basket import measure_rim
from .adapter import INTERFACE, validate
from .checks.descent import limit_descent
from .control import approach, measure
from .completion import REVIEW, Review, carry, deposit, alignment


class Episode:
    def __init__(self, port, out):
        self.port, self.out = port, out
        self.control = port.control
        self.closed = False
        self.end_reason = None
        self.camera = None
        self.before_motion = None
        self.count = 0
        from .objects import Objects

        self.objects = Objects()
        self.review = Review(self.control)

    def record(self, event):
        with (self.out / "events.jsonl").open("a") as f:
            print(json.dumps(redact(event), ensure_ascii=False, allow_nan=False), file=f)

    def handle(self, name, args):
        self.count += 1
        try:
            op = validate(name, args)
            self.record({"call": self.count, "args": args})
        except ValueError as exc:
            error = (
                exc.event.public()
                if isinstance(exc, Denied)
                else {"error": "invalid dual operation"}
            )
            self.record({"call": self.count, "rejected": True, "reply": error})
            return {
                "success": False,
                "contentItems": [{"type": "inputText", "text": json.dumps(error)}],
            }, error
        info, images = {}, []
        if (
            not self.closed
            and op == "finish"
            and self.review.before_finish(self.control, INTERFACE.limit - self.count)
        ):
            info["review"] = REVIEW
            op = "look"
        if op == "finish" and not self.closed:
            self.end_reason = "model_finish"
        if self.closed or op == "finish":
            self.closed = True
            info["message"] = "Session closed. End turn."
        elif op in ("inspect", "compare"):
            try:
                if op == "inspect":
                    info["objects"] = self.objects.inspect(self.camera, args.get("queries", []))
                else:
                    info["relation"] = self.objects.compare(args)
            except (KeyError, ValueError, TypeError) as exc:
                info["error"] = str(exc)
        elif op == "preview":
            try:
                info["paths"] = self.control.preview(args.get("candidates", []), self.camera)
            except ValueError as exc:
                info["error"] = str(exc)
        elif op == "alignment":
            try:
                info["alignment"] = alignment(self.camera, args.get("pixels", []))
            except (ValueError, IndexError, TypeError) as exc:
                info["error"] = str(exc)
        elif op in ("measure", "measure_rim"):
            try:
                if self.camera is None:
                    raise ValueError("先 look")
                if op == "measure_rim":
                    info["rim"] = measure_rim(self.camera, args.get("pixels"))
                else:
                    info["xyz"] = measure(self.camera, args["pixels"][:64])
            except (IndexError, ValueError, KeyError, TypeError) as exc:
                info["error"] = str(exc)
        else:
            previous = self.camera
            pixels = args.get("pixels", [])[:6]
            if op in (
                "move",
                "release",
                "open",
                "place",
                "trial",
                "shift",
                "carry",
                "deposit",
            ):
                try:
                    if op == "place":
                        commands, info["placement"] = self.objects.place(self.control, args)
                    elif op == "deposit":
                        commands = deposit(self.control, args.get("side"), args.get("point", []))
                    elif op == "carry":
                        commands = carry(self.control, self.review.home, args.get("side"), previous)
                    elif op == "trial":
                        commands = self.control.trial(args.get("side"))
                    elif op == "shift":
                        from roz.functions.geometry.object_pose import shift

                        commands = shift(self.control, args["side"], args["point"])
                    elif op == "open":
                        commands = self.control.open_hand(args.get("side"))
                    elif op == "release":
                        commands = self.control.release(args.get("giver"))
                    else:
                        targets = {s: args.get(s, []) for s in ("left", "right")}
                        commands = self.control.plan(targets)
                except (KeyError, ValueError, TypeError) as exc:
                    info["rejected"] = str(exc)
                    commands = []
                notice = None
                if op in ("shift", "move") and commands:
                    # 先核对原请求，避免裁短的路径绕过整段预算。
                    notice = check_steps(len(commands), self.port.remaining_steps)
                    if notice:
                        commands = []
                    elif op == "shift":
                        commands, notice = limit_descent(
                            self.control, args["side"], commands, self.before_motion, previous
                        )
                        self.objects.remember(self.control, args["side"])
                    else:
                        commands, notice, via = approach(self.control, previous, targets, commands)
                        if via is not None:
                            if notice := check_steps(len(commands), self.port.remaining_steps):
                                commands = []
                            else:
                                info["via_xyz"] = via
                if commands and op != "shift":
                    self.objects.held.clear()
                active_plan = info.get("placement", {})
                release_index = len(commands)
                # 交接不延时。普通放置后保持张爪，最后一次操作已无法再取图，
                # 有余量时在同一次操作内多等一步再拍，避免只拍到刚脱手的瞬间。
                if commands and op in ("open", "deposit"):
                    grips = self.control.grips()
                    hand = args["side"]
                    if grips[hand] < 0.5 and all(g >= 0.5 for s, g in grips.items() if s != hand):
                        commands.append(commands[-1].copy())
                        if (
                            self.count == INTERFACE.limit
                            and len(commands) < self.port.remaining_steps
                        ):
                            commands.append(commands[-1].copy())
                for index, command in enumerate(commands, 1):
                    # 放置时可能重规划后缀。首次和替换后均检查完整剩余路径。
                    remaining = self.port.remaining_steps
                    event = check_steps(len(commands) - index + 1, remaining)
                    if event:
                        info["incident"] = event.public()
                        info["executed_steps"] = index - 1
                        self.record({"call": self.count, "incident": event.host()})
                        break
                    if op == "deposit" and index == release_index:
                        from math import dist

                        if dist(self.control.state()[args["side"]], args["point"]) > 0.015:
                            info["release_blocked"] = (
                                "TCP missed release point; still holding. Reobserve."
                            )
                            break
                    guard_deadline()
                    self.record({"action": command.tolist(), "before": self.port.steps})
                    if index == 1:
                        # 相机可复用缓冲区。每次运动只保留它开始前的深度和标定。
                        self.before_motion = {
                            k: copy(previous[k])
                            for k in ("depth", "intrinsic_cv", "extrinsic_cv")
                            if previous is not None and k in previous
                        }
                    closed = self.port.submit(command)
                    if op in ("open", "deposit") and index > release_index:
                        info["settle_steps"] = index - release_index
                    feedback, stop = self.control.tracking(command, executed_steps=index)
                    self.record({"call": self.count, "tracking": feedback, "stop": stop})
                    if stop:
                        info["incident"] = next(
                            f["receipt"] for f in feedback.values() if "receipt" in f
                        )
                    info["feedback"] = feedback
                    if closed:
                        self.end_reason = "step_limit"
                        self.closed = True
                        info["message"] = "Session closed. End turn."
                        break
                    if stop:
                        self.objects.held.clear()
                        info["tracking_stop"] = True
                        break
                    if op == "place" and index == active_plan["hover_after"]:
                        revised, obs = self.objects.reanchor(
                            self.control, self.port.capture(), args, active_plan
                        )
                        info["support"] = obs
                        self.record({"support": obs, "step": self.port.steps})
                        if revised is not None:
                            commands[index:] = revised
                            active_plan = dict(
                                obs["revised"],
                                observe_after=index + obs["revised"]["observe_after"],
                            )
                    if op == "place" and index == active_plan["observe_after"]:
                        fresh = self.port.capture()
                        revised, correction = self.objects.refine(
                            self.control, fresh, args, active_plan
                        )
                        info["correction"] = correction
                        self.record({"alignment": correction, "step": self.port.steps})
                        if revised is not None:
                            commands[index:] = revised
                else:
                    # 跟踪失败、预算耗尽或会话关闭时，不覆盖实际的中断原因。
                    if notice:
                        info["incident"] = notice.public()
                        info["executed_steps"] = len(commands)
                        self.record({"call": self.count, "incident": notice.host()})
            self.objects.items.clear()
            self.objects.labels.clear()
            self.camera = self.port.capture()
            self.objects.observe(self.camera)
            if previous is None:
                info["label_masks"] = self.objects.segmenter is not None
            if args.get("queries"):
                try:
                    info["objects"] = self.objects.inspect(self.camera, args["queries"])
                except (TypeError, ValueError) as exc:
                    info["vision_error"] = str(exc)
            info["grip_commands"] = self.control.grips()
            if previous is not None and pixels and op in ("move", "trial", "place"):
                from .vision import follow

                try:
                    info["tracks"] = follow(previous, self.camera, pixels)
                except (ValueError, IndexError, TypeError):
                    info["tracks"] = [None] * len(pixels)
            frame = Image.fromarray(self.camera["rgb"])
            info.update(
                tcp=self.control.state(),
                size=frame.size,
                step=self.port.steps,
                image=f"{self.count:03}.png",
            )
            images.append(inline_png(frame, self.out / info["image"]))
        self.review.feedback(info)
        self.record({"reply": info})
        # 全量反馈保留在宿主记录，模型只需末端姿态和跟踪偏差。
        brief = {**info, "operations_left": max(0, INTERFACE.limit - self.count)}
        if "feedback" in brief:
            brief["feedback"] = {
                s: {
                    k: v
                    for k, v in f.items()
                    if k in ("approach", "error_mm", "error_deg")
                    or (k == "jaw" and op == "move" and args.get(s))
                }
                for s, f in info["feedback"].items()
            }
        content = [{"type": "inputText", "text": json.dumps(brief, separators=(",", ":"))}] + images
        return {"success": True, "contentItems": content}, info
