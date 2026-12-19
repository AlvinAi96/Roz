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
                "enum": [
                    "look",
                    "align",
                    "mark",
                    "guide",
                    "thread",
                    "rest",
                    "withdraw",
                    "slots",
                    "measure",
                    "preview",
                    "move",
                    "release",
                    "open",
                    "shift",
                    "inspect",
                    "compare",
                    "place",
                    "trial",
                    "finish",
                ],
            },
            "left": {"type": "array", "items": {"type": "number"}},
            "right": {"type": "array", "items": {"type": "number"}},
            "candidates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        s: {"type": "array", "items": {"type": "number"}} for s in ("left", "right")
                    },
                    "additionalProperties": False,
                },
            },
            "queries": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "side": {"type": "string", "enum": ["left", "right"]},
                        "label": {"type": "string"},
                        "pixel": {"type": "array", "items": {"type": "integer"}},
                    },
                    "additionalProperties": False,
                },
            },
            "view": {"type": "string", "enum": ["left", "right", "head"]},
            "relation": {"type": "string", "enum": ["through", "insert"]},
            "item": {"type": "integer"},
            "goal": {"type": "integer"},
            "side": {"type": "string", "enum": ["left", "right", "both"]},
            "forward": {"type": "array", "items": {"type": "number"}},
            "turn": {"type": "number"},
            "point": {"type": "array", "items": {"type": "number"}},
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
look before acting. On continuation preserve completed stages and use the remaining budget for unmet goals. Pixels u right, v down. measure pixels=[[u,v],...] returns visible surface XYZ,
metres, +x right +y away +z up. move left=[x,y,z,yaw_deg,grip], right=same format.
Omit an arm to hold. XYZ locates the fingertip center. Yaw is the closing axis projected onto XY,
CCW from +x. Grip 1=open, 0=close. Optional sixth value fixes approach tilt from down (0 to 75
degrees toward the target from the arm base). Omit tilt to prefer vertical with automatic fallback; avoid explicitly locking tilt on long reaches.
Inspect actual TCP and approach after each motion. A tracking stop cancels remaining waypoints.
Observe before revising. Avoid collisions. No prior solutions, hidden state or other tools.
On look, move, release, trial or inspect request queries=[{"label":"short object noun","pixel":[u,v]},...]
(up to 4, pixel optional) for current visible surface center, spans along major/minor/Z axes, axis degrees,
and grasp_hints [x,y,z,yaw] to refine via depth. Use look with labels first. If no mask, immediately inspect with a pixel, do not repeat identical queries. Use inspect with an interior
pixel to disambiguate, or pixel alone for color patches if missing. Clipped estimates are partial. color_only is an unverified color patch, check box in image. Avoid repeating look. Act before budget runs out.
earlier_plane_occluded is a flat surface seen earlier this episode and now occluded. Use only for
stationary supports, not movable items. Inspect held object and flat destination together. Use op=place side=left OR right item=held ref goal=support
ref to compensate grasp offset, carry, lower open and withdraw on a clear flat surface. If already holding and goal visible or stationary earlier plane, use place immediately without extra shifts. Use only if final yaw is unconstrained. Prefer this for centered
placement on open flat supports, not containers or hooks. Verify after withdrawing. compare item,goal
estimates XY overlap, vertical gap and alignment. Refs expire on new images. For a short test lift from
a grasp-ready pose, trial side=left/right/both closes then raises in place. Inspect returned image.
For rotation and regrasp on the same flat table, prefer trial then rest side point=[x,y] (target fingertip XY) turn=signed CCW degrees from grasp. This lifts, rotates and lowers to original height, stays closed.
Plan the initial grasp so the next hand has room to reach a free part. Use open then withdraw side
to exit straight before moving away. Use withdraw after opening in tight spaces. Budget at least half
the calls for the last precision stage. Prefer actions with queries to separate looks.
For a closed hand use shift side=left/right point=[x,y,z] for TCP translation while preserving
upright orientation. Prefer shift over move when carrying or clearing an occluded goal. If target
is hidden by arm, immediately shift toward free space while querying both objects; do not repeat look.
Use preview candidates=[{left:...,right:...},...] for up to 4 reachability tests before difficult moves.
On a move, optional pixels (up to 6 visible object features BEFORE moving) give approximate optical
flow and XYZ displacement after. Null means lost. Compare against TCP motion and reobserve if unsure.
Grip values are commands only. Close at contact, test lift a little, verify object follows, then lift
well clear. For unspecified carry endpoints bring the load comfortably toward the body, centered in
view with arm separation. Keep coupled grasps synchronized. Move in short increments near contact.
Unless instructed otherwise, preserve the initial stable support orientation. For tall upright
objects prefer a lateral approach with horizontal closing axis, grasp above the base leaving
another band free for transfer. Keep that approach consistent while carrying. If the footprint
overhangs the destination, check orientation before opening. Budget calls for reaching the goal.
For transfer keep giver holding until receiver encloses a free part and closes. Check visually,
then use release giver=left or right to open the giver in place. Separate and independently lift
with receiver, verify load follows. For ordinary placement use open side=left/right at rest once supported. Never use release for ordinary placement.
Inspect after release. Reserve calls for verification. Finish only on observed completion or when
unable to progress. Report uncertainty. Limit 32 calls.
Observe floor_z (minimum fingertip z) and table_z. For low irregular objects prefer pinches pose
[x,y,z,yaw] sampled from local sections, width in m. Check clearance and approach from above.
Grip across the narrow solid section. For objects resting on a table use a stable mid-height band (approximately halfway up the visible side); avoid closing at the table limit. Lift vertically before rotation. For tight containers first rotate high and align, lower vertically at fixed orientation to the original grasp height plus bottom thickness. Recheck after withdrawing. For independent objects complete one at a time when helpful;
leave a successful arm alone. tried counts past attempts near a pose; after slip requery and change
section. Plan orientation using directed visible features before lifting; yaw modulo 180 is ambiguous.
Optional view=left or right on look or move adds a wrist image after head. measure or align with
view uses that camera's pixels. For threading or insertion declare relation=through or insert and
side on final approach. Prefer mark BEFORE grasp with view of stationary protrusion and pixels=[tip,point on shaft toward base].
Use an idle wrist if head clips the scene, measure while visible. Once holding near the tip (within 15cm), prefer thread side with
pixels=[left rim,right rim,upper rim,lower rim] on the moving aperture (two opposing pairs for normal compensation, one pair only if orientation already aligned) to execute axial approach then insertion. Check image and returned alignment, open in place when aligned and no visible slip; retract. Never approach sideways directly to the final insertion point. For estimates only use guide with same arguments.
Move closed to approach, keep orientation, use guide without pixels after movement to update from rigid
grasp. Recheck after insertion. Require positive depth, small lateral error and visible engagement before
open; remeasure if slipped. Alternatively when all visible use align with side, view and pixels=[two opposite inner rim
points, two orthogonal opposite inner rim points, target tip] (5 [u,v] pairs) in one view. Returns
world delta from aperture to tip, normal, signed distance and lateral margins. Adjust in small steps,
observe from another angle if occluded. Only open in place after fresh aligned evidence AND visual
verification of engagement. Release invalidates evidence. For matched left/right pairs preserve anatomical handedness relative to desired forward direction.
Use slots goal=container ref (rim measured independently when outer shell clipped) forward=[dx,dy] for left and right object center XY relative to that
heading. Distinguish handedness from screen position. Allow space for the other part. Move one
at a time through shared space. Keep a firm grasp until close to the support and withdraw both arms
clear of the workspace. For containers check orientation, clearance
and footprint containment with compare and images. Leave time for release and reobservation."""


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


class Episode:
    def __init__(self, port, out):
        self.port, self.out = port, out
        self.control = port.control
        self.closed = False
        self.camera = None
        self.count = 0
        from .objects import Objects

        self.objects = Objects()
        from .recovery import Recovery

        self.recovery = self.objects.recovery = Recovery()
        self.objects.control = self.control
        self.table = None

    def record(self, event):
        with (self.out / "events.jsonl").open("a") as f:
            print(json.dumps(event, ensure_ascii=False, allow_nan=False), file=f)

    def view(self, args):
        """测距总是对应最近一次公开取图的同名相机。"""
        view = args.get("view", "head")
        if view == "head" and self.camera is not None:
            return self.camera
        if view not in getattr(self.port, "wrists", {}):
            raise ValueError("相机不可用")
        return self.port.wrists[view]

    def handle(self, name, args):
        self.count += 1
        self.record({"call": self.count, "args": args})
        op = args["op"]
        info, images = {}, []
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
                info["paths"] = self.control.preview(args.get("candidates", []))
            except ValueError as exc:
                info["error"] = str(exc)
        elif op == "slots":
            from roz_manipulation.contact import paired_slots

            try:
                goal = self.objects.items[args["goal"]]
                if "rim" in goal:
                    goal = goal["rim"]
                elif goal["clipped"]:
                    raise ValueError("容器截断")
                info["pair_xy"] = paired_slots(goal["center"], goal["span"], args["forward"])
            except (ValueError, KeyError, TypeError) as exc:
                info["error"] = str(exc)
        elif op == "mark":
            self.recovery.clearance.clear()
            self.recovery.pin = None
            try:
                info["axis"] = self.recovery.mark(measure(self.view(args), args["pixels"]))
            except (KeyError, ValueError, TypeError, IndexError) as exc:
                info["error"] = str(exc)
        elif op in ("align", "guide"):
            from roz_manipulation.contact import alignment

            try:
                side = args["side"]
                if side not in ("left", "right"):
                    raise ValueError("指定单臂")
                self.recovery.clearance.pop(side, None)
                self.recovery.guard[side] = args.get("relation", "through")
                points = measure(self.view(args), args.get("pixels", []))
                result = (
                    alignment(points)
                    if op == "align"
                    else self.recovery.guide(self.control, side, points)
                )
                info["alignment"] = result
                if result["aligned"]:
                    self.recovery.clearance[side] = self.port.steps
            except (KeyError, ValueError, TypeError, IndexError) as exc:
                info["error"] = str(exc)
        elif op == "measure":
            try:
                if self.camera is None:
                    raise ValueError("先 look")
                info["xyz"] = measure(self.view(args), args["pixels"][:64])
            except (IndexError, ValueError, KeyError, TypeError) as exc:
                info["error"] = str(exc)
        else:
            previous = self.camera
            pixels = args.get("pixels", [])[:6]
            if op in (
                "rest",
                "withdraw",
                "thread",
                "move",
                "release",
                "open",
                "place",
                "trial",
                "shift",
            ):
                try:
                    self.recovery.check(args, self.control, self.port.steps)
                    if op == "rest":
                        commands = self.recovery.rest(
                            self.control, args["side"], args["point"], args["turn"]
                        )
                    elif op == "withdraw":
                        commands = self.recovery.withdraw(self.control, args["side"])
                    elif op == "thread":
                        side = args["side"]
                        if side not in ("left", "right"):
                            raise ValueError("指定穿入手")
                        self.recovery.guard[side] = "through"
                        self.recovery.clearance.pop(side, None)
                        commands, info["entry"] = self.recovery.thread(
                            self.control, side, measure(self.view(args), pixels)
                        )
                    elif op == "place":
                        commands, info["placement"] = self.objects.place(self.control, args)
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
                if commands and op == "trial":
                    self.recovery.remember(self.control, args["side"])
                if op == "shift" and commands:
                    self.objects.remember(self.control, args["side"])
                elif commands:
                    self.objects.held.clear()
                active_plan = info.get("placement", {})
                for index, command in enumerate(commands, 1):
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
                if (
                    op == "thread"
                    and commands
                    and not self.closed
                    and not info.get("tracking_stop")
                ):
                    result = self.recovery.guide(self.control, side, [])
                    info["alignment"] = result
                    if result["aligned"]:
                        self.recovery.clearance[side] = self.port.steps
            self.objects.items.clear()
            self.objects.labels.clear()
            self.camera = self.port.capture()
            if previous is None:
                from roz_manipulation.contact import table

                try:
                    self.table = table(self.camera)
                except (ValueError, KeyError):
                    self.table = None
                for arm in self.control.arms.values():
                    if hasattr(arm, "calibrate"):
                        arm.calibrate(self.table)
            info.update(
                table_z=self.table, floor_z=getattr(self.control.arms["left"], "floor", None)
            )
            for s in list(self.recovery.grasps):
                if self.control.grips()[s] > 0.5 or info.get("tracking_stop"):
                    self.recovery.grasps.pop(s)
            for s in list(self.recovery.offsets):
                if self.control.grips()[s] > 0.5 or info.get("tracking_stop"):
                    self.recovery.offsets.pop(s)
            for s in list(self.recovery.guard):
                if self.control.grips()[s] > 0.5:
                    del self.recovery.guard[s]
                    self.recovery.clearance.pop(s, None)
            self.objects.observe(self.camera)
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
            if args.get("view") in ("left", "right"):
                try:
                    wrist = Image.fromarray(self.view(args)["rgb"])
                    info["wrist"] = f"{self.count:03}-{args['view']}.png"
                    path = self.out / info["wrist"]
                    wrist.save(path)
                    images.append(
                        {
                            "type": "inputImage",
                            "imageUrl": "data:image/png;base64,"
                            + base64.b64encode(path.read_bytes()).decode(),
                        }
                    )
                except ValueError as exc:
                    info["view_error"] = str(exc)
        self.record({"reply": info})
        # 全量反馈保留在宿主记录，模型只需末端姿态和跟踪偏差。
        brief = {**info, "remaining": max(0, 32 - self.count)}
        if "feedback" in brief:
            brief["feedback"] = {
                s: {k: v for k, v in f.items() if k in ("approach", "error_mm", "error_deg")}
                for s, f in info["feedback"].items()
            }
        content = [{"type": "inputText", "text": json.dumps(brief, separators=(",", ":"))}] + images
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
