"""从独立的 RoboTwin 工作目录启动一次无专家轨迹的在线试跑。"""

import argparse
import base64
import io
import json
import time
from pathlib import Path

from PIL import Image

from roz.agent.provider import ProductClient
from .backend import TASKS, start
from .control import Control, measure

TOOL = {
    "type": "function",
    "name": "dual",
    "description": "Observe, measure head-camera pixels, move two arms, or finish.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "op": {"type": "string", "enum": ["look", "measure", "move", "finish"]},
            "left": {"type": "array", "items": {"type": "number"}},
            "right": {"type": "array", "items": {"type": "number"}},
            "pixels": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}},
        },
        "required": ["op"],
        "additionalProperties": False,
    },
}
BASE = """You control a simulated dual arm robot. Only use dual. First look, then measure visible
object pixels for 3D, act and verify by images. Head image x right, y down. World metres:
+x right, +y away, +z up. measure pixels=[[u,v],...] gives visible surface xyz in order.
move left=[x,y,z,yaw_deg,grip], right=same schema. Omit arm to hold. Both move together.
XYZ is center between fingertips. Vertical approach. Yaw is the horizontal finger CLOSING axis
measured CCW from world +x, not object axis. Grip 1=open (about 9 cm), 0=close.
Approach above target open, descend open, close separately at same pose, then lift.
For cylindrical handles pinch across their width at the cylinder center below the visible top.
Stay above table. For straight lifts and descents keep yaw fixed. Avoid inter-arm collisions.
Each motion returns a new image. Recover from misses using new observations. Finish when done
or stopped. No shell, hidden state, expert data or other tools. Limit 32 tool calls."""


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


class Episode:
    def __init__(self, env, out):
        self.env, self.out = env, out
        self.control = Control(env)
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
        elif op == "measure":
            try:
                if self.camera is None:
                    raise ValueError("先 look")
                info["xyz"] = measure(self.camera, args["pixels"][:64])
            except (IndexError, ValueError, KeyError, TypeError) as exc:
                info["error"] = str(exc)
        else:
            if op == "move":
                try:
                    commands = self.control.plan({s: args.get(s, []) for s in ("left", "right")})
                except (ValueError, TypeError) as exc:
                    info["rejected"] = str(exc)
                    commands = []
                for command in commands:
                    self.record({"action": command.tolist(), "before": self.env.take_action_cnt})
                    self.env.take_action(command, action_type="qpos")
                    if self.env.eval_success or self.env.take_action_cnt >= self.env.step_lim:
                        self.closed = True
                        info["message"] = "Session closed. End turn."
                        break
            self.camera = self.env.get_obs()["observation"]["head_camera"]
            frame = Image.fromarray(self.camera["rgb"])
            info.update(
                tcp=self.control.state(),
                size=frame.size,
                step=self.env.take_action_cnt,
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
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    t0 = time.monotonic()
    summary = dict(task=args.task, seed=args.seed, instruction=TASKS[args.task], native="UNKNOWN")
    client = ProductClient(
        model_config={"model": "gpt-6.3-astra", "model_reasoning_effort": "medium"}
    )
    try:
        env = start(args.task, args.seed)
        episode = Episode(env, args.out)
        client.open()
        t1 = time.monotonic()
        reply = client.run(
            TASKS[args.task], BASE, [TOOL], episode.handle, timeout=480, max_tools=32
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
