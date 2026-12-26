"""从独立的 RoboTwin 工作目录启动一次无专家轨迹的在线试跑。"""

import argparse
import base64
import io
import json
import time
from pathlib import Path

from PIL import Image

from roz.agent.provider import ProductClient
from roz.checks.common.access import Denied
from roz.checks.common.budget import check_steps, guard_deadline
from roz.benchmarks.robotwin.adapter import INTERFACE, validate
from roz.runtime.policy import Policy, mode
from .backend import task_names, first_stable, instruction, RobotPort, score_final
from .control import measure
from .completion import REVIEW, Review, carry, deposit, alignment


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


class Episode:
    def __init__(self, port, out):
        self.port, self.out = port, out
        self.control = port.control
        self.closed = False
        self.end_reason = None
        self.camera = None
        self.count = 0
        from .objects import Objects

        self.objects = Objects()
        self.review = Review(self.control)

    def record(self, event):
        with (self.out / "events.jsonl").open("a") as f:
            print(json.dumps(event, ensure_ascii=False, allow_nan=False), file=f)

    def handle(self, name, args):
        self.count += 1
        try:
            op = validate(name, args)
            self.record({"call": self.count, "args": args})
        except ValueError as exc:
            error = exc.event.public() if isinstance(exc, Denied) else {"error": "invalid dual operation"}
            self.record({"call": self.count, "rejected": True, "reply": error})
            return {"success": False, "contentItems": [{"type": "inputText", "text": json.dumps(error)}]}, error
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
                    info["objects"] = self.objects.inspect(
                        self.camera, args.get("queries", [])
                    )
                else:
                    info["relation"] = self.objects.compare(args)
            except (KeyError, ValueError, TypeError) as exc:
                info["error"] = str(exc)
        elif op == "preview":
            try:
                info["paths"] = self.control.preview(args.get("candidates", []))
            except ValueError as exc:
                info["error"] = str(exc)
        elif op == "alignment":
            try:
                info["alignment"] = alignment(self.camera, args.get("pixels", []))
            except (ValueError, IndexError, TypeError) as exc:
                info["error"] = str(exc)
        elif op == "measure":
            try:
                if self.camera is None:
                    raise ValueError("先 look")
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
                        commands, info["placement"] = self.objects.place(
                            self.control, args
                        )
                    elif op == "deposit":
                        commands = deposit(
                            self.control, args.get("side"), args.get("point", [])
                        )
                    elif op == "carry":
                        commands = carry(
                            self.control, self.review.home, args.get("side")
                        )
                    elif op == "trial":
                        commands = self.control.trial(args.get("side"))
                    elif op == "shift":
                        from roz_manipulation.geometry import shift

                        commands = shift(self.control, args["side"], args["point"])
                    elif op == "open":
                        commands = self.control.open_hand(args.get("side"))
                    elif op == "release":
                        commands = self.control.release(args.get("giver"))
                    else:
                        commands = self.control.plan(
                            {s: args.get(s, []) for s in ("left", "right")}
                        )
                except (KeyError, ValueError, TypeError) as exc:
                    info["rejected"] = str(exc)
                    commands = []
                if op == "shift" and commands:
                    self.objects.remember(self.control, args["side"])
                elif commands:
                    self.objects.held.clear()
                active_plan = info.get("placement", {})
                release_index = len(commands)
                # 普通放下后维持张爪一拍，让物体脱离。交接或另一手持物时不延长动作。
                if commands and op in ("open", "deposit"):
                    grips = self.control.grips()
                    hand = args["side"]
                    if grips[hand] < 0.5 and all(
                        g >= 0.5 for s, g in grips.items() if s != hand
                    ):
                        commands.append(commands[-1].copy())
                for index, command in enumerate(commands, 1):
                    # 放置时可能重规划后缀。首次和替换后均检查完整剩余路径。
                    remaining = self.port.remaining_steps
                    if event := check_steps(len(commands) - index + 1, remaining):
                        info["incident"] = event.public()
                        info["executed_steps"] = index - 1
                        self.record({"call": self.count, "incident": event.host()})
                        break
                    if op == "deposit" and index == release_index:
                        from math import dist

                        if (
                            dist(self.control.state()[args["side"]], args["point"])
                            > 0.015
                        ):
                            info["release_blocked"] = (
                                "TCP missed release point; still holding. Reobserve."
                            )
                            break
                    guard_deadline()
                    self.record({"action": command.tolist(), "before": self.port.steps})
                    closed = self.port.submit(command)
                    if op in ("open", "deposit") and index > release_index:
                        info["settle_steps"] = 1
                    feedback, stop = self.control.tracking(command, executed_steps=index)
                    self.record({"call": self.count, "tracking": feedback, "stop": stop})
                    if stop:
                        info["incident"] = next(f["receipt"] for f in feedback.values() if "receipt" in f)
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
            buf = io.BytesIO()
            frame.save(buf, "PNG")
            (self.out / info["image"]).write_bytes(buf.getvalue())
            images.append(
                {
                    "type": "inputImage",
                    "imageUrl": "data:image/png;base64,"
                    + base64.b64encode(buf.getvalue()).decode(),
                }
            )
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
                }
                for s, f in info["feedback"].items()
            }
        content = [
            {"type": "inputText", "text": json.dumps(brief, separators=(",", ":"))}
        ] + images
        return {"success": True, "contentItems": content}, info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=task_names())
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    t0 = time.monotonic()
    import hashlib

    selected = mode()
    tool, notes = INTERFACE.describe(selected)
    summary = dict(
        policy_mode=selected,
        policy_sha256=hashlib.sha256(
            json.dumps([INTERFACE.profile.instructions(), notes, tool], sort_keys=True).encode()
        ).hexdigest(),
        task=args.task,
        requested_seed=args.seed,
        seed=None,
        skipped_seeds=[],
        instruction=instruction(args.task),
        native="UNKNOWN",
    )
    client = ProductClient(
        model_config={"model": "gpt-6.3-astra", "model_reasoning_effort": "medium"}
    )
    try:
        env, summary["seed"] = first_stable(args.task, args.seed, summary["skipped_seeds"])
        episode = Episode(RobotPort(env), args.out)
        policy = Policy(INTERFACE, episode.handle, args.out, selected)
        client.open()
        t1 = time.monotonic()
        reply = client.run(
            summary["instruction"],
            policy.instructions,
            [policy.tool],
            policy.handle,
            timeout=480,
            max_tools=INTERFACE.limit,
        )
        episode.closed = True
        save(args.out / "agent.json", reply)
        trace = args.out / "events.jsonl"
        if trace.is_file():
            summary["events_sha256"] = hashlib.sha256(trace.read_bytes()).hexdigest()
        summary["segmentation"] = "sam3" if episode.objects.segmenter is not None else "disabled"
        summary.update(
            status=reply["status"],
            steps=env.take_action_cnt,
            calls=episode.count,
            model=reply["model"],
            usage=reply["provider_usage"],
            online_s=time.monotonic() - t1,
        )
        if reply["status"] == "completed" and env.take_action_cnt:
            summary["end_reason"] = episode.end_reason or "model_return"
            summary["native"] = score_final(env, summary["end_reason"])
    finally:
        client.close()
        summary["elapsed_s"] = time.monotonic() - t0
        save(args.out / "result.json", summary)
        print(summary, flush=True)
    return 0 if summary["native"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
