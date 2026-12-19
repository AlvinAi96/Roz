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
        self.recovery = None
        self.first = None
        self.planes = {}
        self.held = {}

    def remember(self, control, side):
        """仅为刚观察到的单一近手候选保存相对偏移，开爪或换手即失效。"""
        if side not in control.arms or control.grips()[side] >= 0.5:
            self.held.clear()
            return
        p, r = control.arms[side].fk(control.read(side)[:-1])
        options = {}
        for ref, x in self.items.items():
            label = self.labels[ref]
            delta = np.asarray(x["center"]) - p
            if (
                not label
                or x["source"] != "sam3"
                or x["clipped"]
                or np.linalg.norm(delta) > max(x["span"]) * 0.6
            ):
                continue
            options.setdefault(label, []).append((r.T @ delta, x))
        for label, candidates in options.items():
            if max(np.linalg.norm(v[0] - candidates[0][0]) for v in candidates) < 0.005:
                self.held[(side, label)] = candidates[0]

    def estimated(self, control, side, obj, label):
        """用局部重观测核对投影，无法关联时保持原来的截断拒绝。"""
        if not obj["clipped"] or (side, label) not in self.held or control.grips()[side] >= 0.5:
            return obj
        offset, previous = self.held[(side, label)]
        p, r = control.arms[side].fk(control.read(side)[:-1])
        center = p + r @ offset
        delta = np.subtract(obj["center"], center)
        if np.linalg.norm(delta) > 0.05 or max(obj["span"]) < 0.5 * max(previous["span"]):
            return obj
        return dict(previous, center=center.tolist(), source="tracked_partial")

    def observe(self, camera):
        """仅保留本回合第一张公开 RGB-D，固定相机用于补证被遮挡的平面。"""
        if self.first is None:
            self.first = {k: v.copy() for k, v in camera.items()}

    def support(self, camera, label, found):
        """只在当前深度支持遮挡解释时补充初始平面，其他时候以新帧为准。"""
        if self.first is None or not label or not self.segmenter:
            return found
        if not all(np.allclose(camera[k], self.first[k]) for k in ("extrinsic_cv", "intrinsic_cv")):
            return found
        if label not in self.planes:
            prior = instances(self.first, self.segmenter, label)
            if not prior:
                prior = color_candidates(self.first, label)
            flat = [
                x
                for x in prior
                if x["span"][2] < 0.012 and min(x["span"][:2]) > 0.025 and not x["clipped"]
            ]
            self.planes[label] = flat[0] if len(flat) == 1 else None
        plane = self.planes[label]
        if plane is None:
            return found
        l, t, r, b = plane["box"]
        region = np.s_[t : b + 1, l : r + 1]
        old = self.first["depth"].squeeze()[region].astype(float)
        new = camera["depth"].squeeze()[region].astype(float)
        if np.mean((old > 0) & (new > 0) & (new + 15 < old)) < 0.25:
            return found
        for x in found:
            if (
                x["span"][2] > 0.025
                or np.linalg.norm(np.subtract(x["center"], plane["center"]))
                > max(plane["span"]) / 1.5
            ):
                self.planes[label] = None
                return found
        return [dict(plane, source="earlier_plane_occluded")]

    def inspect(self, camera, queries):
        """同一帧批量获取候选，漏检可改用点选。"""
        if camera is None or not 1 <= len(queries) <= 4:
            raise ValueError("先观察，再提供一至四个查询")
        result = []
        for query in queries:
            try:
                items = instances(
                    camera,
                    self.segmenter,
                    query.get("label", ""),
                    query.get("pixel"),
                    opening=self.control.arms["left"].opening if self.recovery else None,
                )
                if not items and "pixel" not in query and "label" in query:
                    items = color_candidates(camera, query["label"])
                if "pixel" not in query and (not items or items[0]["span"][2] < 0.012):
                    items = self.support(camera, query.get("label", ""), items)
            except (RuntimeError, OSError):
                result.append({"error": "分割不可用，请仅用 pixel"})
                continue
            except ValueError as exc:
                result.append({"error": str(exc)})
                continue
            group = []
            for x in items:
                rows = x.pop("sections", [])
                if rows:
                    side = query.get("side") or ("left" if x["center"][0] < 0 else "right")
                    x["pinches"] = self.recovery.rank(side, rows, self.control.arms[side].floor)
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
        obj, goal = self.pair(args)
        item = self.estimated(control, args["side"], obj, self.labels[args["item"]])
        commands, plan = placement(control, args["side"], item, goal)
        plan["estimate_source"] = item["source"]
        return commands, plan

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
        if np.linalg.norm(error[:2]) < max(0.005, 0.2 * min(goal["span"][:2])) and gap <= 0.008:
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
        return path, dict(status="observed", delta=delta.round(4).tolist(), revised=meta)
