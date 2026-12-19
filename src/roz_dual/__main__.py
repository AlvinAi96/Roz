"""从独立的 RoboTwin 工作目录启动一次无专家轨迹的在线试跑。"""

import argparse
import base64
import io
import json
import time
from pathlib import Path

from PIL import Image

from roz.agent.provider import ProductClient
from .backend import task_names, start, instruction, RobotPort
from .control import measure

TOOL = {
    "type": "function",
    "name": "dual",
    "description": "Observe, measure head-camera pixels, move two arms, or finish.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "op": {
                "type": "string",
                "enum": ["look", "measure", "preview", "move", "release", "finish"],
            },
            "left": {"type": "array", "items": {"type": "number"}},
            "right": {"type": "array", "items": {"type": "number"}},
            "candidates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        s: {"type": "array", "items": {"type": "number"}}
                        for s in ("left", "right")
                    },
                    "additionalProperties": False,
                },
            },
            "giver": {"type": "string", "enum": ["left", "right"]},
            "pixels": {
                "type": "array",
                "items": {"type": "array", "items": {"type": "integer"}},
            },
        },
        "required": ["op"],
        "additionalProperties": False,
    },
}
BASE = """Use only dual. Work from the current instruction, head image, pixel depth and proprioception.
look before acting. Pixels u right, v down. measure pixels=[[u,v],...] returns visible surface XYZ,
metres, +x right +y away +z up. move left=[x,y,z,yaw_deg,grip], right=same format.
Omit an arm to hold. XYZ locates the fingertip center. Yaw is the closing axis projected onto XY,
CCW from +x. Grip 1=open, 0=close. Optional sixth value fixes approach tilt from down (0 to 75
degrees toward the target from the arm base). Otherwise vertical is preferred with automatic tilt.
Inspect actual TCP and approach after each motion. A tracking stop cancels remaining waypoints.
Observe before revising. Avoid collisions. No prior solutions, hidden state or other tools.
Use preview candidates=[{left:...,right:...},...] for up to 4 reachability tests before difficult moves.
On a move, optional pixels (up to 6 visible object features BEFORE moving) give approximate optical
flow and XYZ displacement after. Null means lost. Compare against TCP motion and reobserve if unsure.
Grip values are commands only. Close at contact, test lift a little, verify object follows, then lift
well clear. For unspecified carry endpoints bring the load comfortably toward the body, centered in
view with arm separation. Keep coupled grasps synchronized. Move in short increments near contact.
For transfer keep giver holding until receiver encloses a free part and closes. Check visually,
then use release giver=left or right to open the giver in place. Separate and independently lift
with receiver, verify load follows. For placement fully open (1) once supported before withdrawing.
Inspect after release. Reserve calls for verification. Finish only on observed completion or when
unable to progress. Report uncertainty. Limit 32 calls."""


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


class Episode:
    def __init__(self, port, out):
        self.port, self.out = port, out
        self.control = port.control
        self.closed = False
        self.camera = None
        self.count = 0

    def record(self, event):
        with (self.out / "events.jsonl").open("a") as f:
            print(json.dumps(event, ensure_ascii=False, allow_nan=False), file=f)

    def handle(self, name, args):
        self.count += 1
        self.record({"call": self.count, "args": args})
        op = args["op"]
        info, images = {}, []
        if self.closed or op == "finish":
            self.closed = True
            info["message"] = "Session closed. End turn."
        elif op == "preview":
            try:
                info["paths"] = self.control.preview(args.get("candidates", []))
            except ValueError as exc:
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
            if op in ("move", "release"):
                try:
                    if op == "release":
                        commands = self.control.release(args.get("giver"))
                    else:
                        commands = self.control.plan(
                            {s: args.get(s, []) for s in ("left", "right")}
                        )
                except (ValueError, TypeError) as exc:
                    info["rejected"] = str(exc)
                    commands = []
                for command in commands:
                    self.record({"action": command.tolist(), "before": self.port.steps})
                    closed = self.port.submit(command)
                    feedback, stop = self.control.tracking(command)
                    self.record({"tracking": feedback, "stop": stop})
                    info["feedback"] = feedback
                    if closed:
                        self.closed = True
                        info["message"] = "Session closed. End turn."
                        break
                    if stop:
                        info["tracking_stop"] = True
                        break
            self.camera = self.port.capture()
            info["grip_commands"] = self.control.grips()
            if previous is not None and pixels and op == "move":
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
        self.record({"reply": info})
        content = [{"type": "inputText", "text": json.dumps(info)}] + images
        return {"success": True, "contentItems": content}, info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=task_names())
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    t0 = time.monotonic()
    summary = dict(
        task=args.task,
        seed=args.seed,
        instruction=instruction(args.task),
        native="UNKNOWN",
    )
    client = ProductClient(
        model_config={"model": "gpt-6.3-astra", "model_reasoning_effort": "medium"}
    )
    try:
        env = start(args.task, args.seed)
        episode = Episode(RobotPort(env), args.out)
        client.open()
        t1 = time.monotonic()
        reply = client.run(
            summary["instruction"],
            BASE,
            [TOOL],
            episode.handle,
            timeout=480,
            max_tools=32,
        )
        episode.closed = True
        save(args.out / "agent.json", reply)
        summary.update(
            status=reply["status"],
            steps=env.take_action_cnt,
            calls=episode.count,
            model=reply["model"],
            usage=reply["provider_usage"],
            online_s=time.monotonic() - t1,
        )
        if reply["status"] == "completed" and env.take_action_cnt:
            summary["native"] = "PASS" if env.eval_success else "FAIL"
    finally:
        client.close()
        summary["elapsed_s"] = time.monotonic() - t0
        save(args.out / "result.json", summary)
        print(summary, flush=True)
    return 0 if summary["native"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
