"""将单帧局部引用和几何结果映射到双臂工具，移动后引用失效。"""

import os
import numpy as np
from roz_manipulation.perception import instances, color_candidates
from roz_manipulation.geometry import grasps, relations, placement


class Objects:
    def __init__(self):
        self.segmenter = None
        if os.getenv("ROZ_DUAL_SAM3"):
            from roz.tools.sam3 import Sam3

            self.segmenter = Sam3(os.environ["ROZ_DUAL_SAM3"], timeout=12)
        self.items = {}
        self.labels = {}
        self.serial = 0

    def inspect(self, camera, queries):
        """同一帧批量获取候选，漏检可改用点选。"""
        if camera is None or not 1 <= len(queries) <= 4:
            raise ValueError("先观察，再提供一至四个查询")
        result = []
        for query in queries:
            try:
                items = instances(
                    camera, self.segmenter, query.get("label", ""), query.get("pixel")
                )
                if not items and "pixel" not in query and "label" in query:
                    items = color_candidates(camera, query["label"])
            except (RuntimeError, OSError):
                result.append({"error": "分割不可用，请仅用 pixel"})
                continue
            except ValueError as exc:
                result.append({"error": str(exc)})
                continue
            group = []
            for x in items:
                self.serial += 1
                self.items[self.serial] = x
                self.labels[self.serial] = query.get("label", "")
                group.append(dict(x, ref=self.serial, grasp_hints=grasps(x)))
            result.append(group)
        return result

    def pair(self, args):
        a, b = args["item"], args["goal"]
        if a == b or a not in self.items or b not in self.items:
            raise ValueError("需要同一画面的不同有效引用")
        return self.items[a], self.items[b]

    def compare(self, args):
        return relations(*self.pair(args))

    def place(self, control, args):
        return placement(control, args["side"], *self.pair(args))

    def refine(self, control, camera, args, planned):
        """下降前用新视角重新关联持物。歧义、截断或不可达时不盲目更新。"""
        obj, goal = self.pair(args)
        side = args["side"]
        label = self.labels[args["item"]]
        if not label or not self.segmenter:
            return None, {"status": "no_label"}
        arm = control.arms[side]
        p, r = arm.fk(control.read(side)[:-1])
        expected = p + r @ planned["offset_tool"]
        try:
            detections = instances(camera, self.segmenter, label)
        except (ValueError, RuntimeError, OSError):
            return None, {"status": "unavailable"}
        options = []
        for x in detections:
            error = np.asarray(x["center"]) - expected
            if (
                not x["clipped"]
                and np.linalg.norm(error) < 0.06
                and 0.7 * max(obj["span"]) <= max(x["span"]) <= 1.3 * max(obj["span"])
            ):
                options.append((x, error))
        if len(options) != 1:
            return None, {"status": "uncertain"}
        observed, error = options[0]
        details = dict(residual=error.round(4).tolist(), observed=observed["center"])
        gap = relations(observed, goal)["gap_z"]
        details["gap_z"] = gap
        if (
            np.linalg.norm(error[:2]) < max(0.005, 0.2 * min(goal["span"][:2]))
            and gap <= 0.008
        ):
            return None, dict(details, status="aligned")
        try:
            path, meta = placement(control, side, observed, goal, descending=True)
        except ValueError:
            return None, dict(details, status="unreachable")
        return path, dict(details, status="corrected", revised=meta)

    def reanchor(self, control, camera, args, plan):
        """悬停时支撑面可能已解除遮挡。仅接纳一致且更完整的目标。"""
        obj, goal = self.pair(args)
        label = self.labels[args["goal"]]
        x, y, x1, y1 = goal["box"]
        pixel = [(x + x1) // 2, (y + y1) // 2]
        try:
            matches = instances(camera, self.segmenter, label, pixel)
        except (RuntimeError, OSError, ValueError):
            return None, {"status": "missing"}
        if not matches:
            return None, {"status": "missing"}
        match = matches[0]
        delta = np.subtract(match["center"], goal["center"])
        if (
            match["clipped"]
            or abs(delta[2]) > 0.01
            or np.linalg.norm(delta[:2]) > 0.5 * max(goal["span"][:2])
            or np.prod(match["span"][:2]) < np.prod(goal["span"][:2])
            or match["span"][2] > 0.025
        ):
            return None, {"status": "ambiguous"}
        side = args["side"]
        arm = control.arms[side]
        p, r = arm.fk(control.read(side)[:-1])
        held = dict(obj, center=(p + r @ plan["offset_tool"]).tolist())
        try:
            path, meta = placement(control, side, held, match, descending=True)
        except ValueError:
            return None, {"status": "unreachable"}
        self.items[args["goal"]] = match
        return path, dict(
            status="observed", delta=delta.round(4).tolist(), revised=meta
        )
