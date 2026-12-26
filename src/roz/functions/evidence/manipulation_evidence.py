"""闭环抓放共用的预算、当前观测和阶段回执。"""

from roz.functions.evidence.evidence import sample


class Manipulation:
    def __init__(self, runtime, name, max_steps, *, require_segmenter=True):
        if type(max_steps) is not int or not 1 <= max_steps <= 1000:
            raise ValueError("max_steps 须在 1 到 1000 之间")
        self.runtime = runtime
        self.name = name
        self.start = runtime.actions
        self.limit = max_steps
        self.evidence = []
        self.enabled = (
            not runtime.access.privileged
            and runtime.access.sensors == "rgbd"
            and getattr(runtime.backend, "controller_name", None) == "JOINT_POSITION"
            and bool(runtime.sensor_motion.pyroki_socket)
            and (not require_segmenter or runtime.measurements.segmenter is not None)
        )

    def note(self, step, result):
        recorded = {
            "step": step,
            "status": result.get("status"),
            "event": result.get("evidence_event"),
            "reason": result.get("reason"),
        }
        if result.get("attempts"):
            recorded["attempts"] = result["attempts"]
        self.evidence.append(recorded)
        return result

    def call(self, step, tool, **arguments):
        return self.note(step, self.runtime.tool(tool, arguments))

    def remaining(self):
        budget = self.runtime.budget()
        return max(
            0,
            min(
                self.limit - (self.runtime.actions - self.start),
                budget["actions_remaining"] - budget["reserve"],
            ),
        )

    def move(self, step, plan, grip, cap, *, pace_check=False):
        available = min(cap, self.remaining())
        if not available:
            return self.note(step, {"status": "UNKNOWN", "reason": "闭环动作预算已用完"})
        return self.call(
            step,
            "execute_joint_path",
            plan_id=plan["plan_id"],
            gripper=grip,
            max_steps=available,
            **({"pace_check": True} if pace_check else {}),
        )

    def hand(self, command):
        available = min(24, self.remaining())
        if available < 10:
            return self.note(command, {"status": "UNKNOWN", "reason": "夹爪开合预算不足"})
        return self.call(command, "gripper", command=command, max_steps=available)

    def stop(self, step, evidence, **fields):
        reason = evidence.get("reason") or "当前证据不足"
        return self.result(evidence.get("status", "UNKNOWN"), step, reason, **fields)

    def result(self, status, step, reason, **fields):
        result = dict(
            status=status,
            operation=self.name,
            step=step,
            reason=reason,
            actual_steps=self.runtime.actions - self.start,
            evidence=self.evidence,
            branch=self.runtime.branch,
            scene_revision=self.runtime.scene_revision,
            **fields,
        )
        event = self.runtime.event("manipulation_result", result=result)
        return {**result, "evidence_event": event["id"]}

    def capture(self, step, camera, reference_id, *, resolution=None):
        measurements = self.runtime.measurements
        item = measurements.candidates[reference_id]
        reference = measurements.observations[item["obs_id"]]
        options = {"camera": camera}
        if resolution is None and reference["camera"] == camera:
            resolution = reference["calibration"]["height"]
        if resolution in getattr(self.runtime.backend, "capture_resolutions", ()):
            options["resolution"] = resolution
        return self.call(step, "capture", **options)

    def measure(self, step, camera, target, reference_id, *, resolution=None):
        frame = self.capture(step, camera, reference_id, resolution=resolution)
        if frame["status"] != "PASS":
            return frame
        return self.call(step, "measure", obs_id=frame["obs_id"], target=target)

    def match(
        self,
        target_id,
        reference_id,
        phase,
        camera,
        target,
        *,
        resolution=None,
        alternate_view=False,
        prompt_fallback=False,
    ):
        measured = self.measure(phase, camera, target, reference_id, resolution=resolution)
        if measured["status"] != "PASS":
            return measured
        match = self.match_candidates(target_id, reference_id, phase, measured)
        if match["status"] == "PASS":
            return match
        if alternate_view:
            runtime = self.runtime
            observed = runtime.access.observation(
                runtime.backend.observe(), runtime.meta["instruction"]
            )
            other = next((name for name in observed.get("cameras", ()) if name != camera), None)
            if other is not None:
                other_match = self.match(
                    target_id,
                    reference_id,
                    phase,
                    other,
                    target,
                    resolution=resolution,
                    prompt_fallback=prompt_fallback,
                )
                if other_match["status"] == "PASS" or not prompt_fallback:
                    return other_match
        if phase == "while_held":
            from roz.functions.geometry.held_projection import measure_held_projection

            projected = measure_held_projection(self.runtime, reference_id, measured["obs_id"])
            if projected is not None:
                checked = self.match_candidates(target_id, reference_id, phase, projected)
                if checked["status"] == "PASS":
                    return checked
        words = target.split()
        if prompt_fallback and len(words) > 1:
            # 遮挡和视角变化可能使长描述漏检，仍用原观测核对返回候选的位置和外观。
            shortened = " ".join((words[0], words[-1])) if len(words) > 2 else words[-1]
            for prompt in dict.fromkeys((shortened, words[-1])):
                retry = self.note(
                    "target_prompt_retry",
                    self.runtime.measurements.measure_with_prompt(
                        measured["obs_id"], target, prompt
                    ),
                )
                if retry["status"] == "PASS":
                    match = self.match_candidates(target_id, reference_id, phase, retry)
                    if match["status"] == "PASS":
                        return match
        return match

    def match_candidates(self, target_id, reference_id, phase, measured):
        """语义分割只提出候选，当前分支的身份和几何检查独立作出判定。"""
        for item in measured["candidates"]:
            if not item["quality"]["usable_3d"]:
                continue
            identity = self.call(
                phase,
                "verify_target",
                target_id=target_id,
                reference_id=reference_id,
                candidate_id=item["candidate_id"],
                phase=phase,
            )
            if identity["status"] == "PASS":
                candidate_id = item["candidate_id"]
                prior = self.runtime.measurements.verified_lifts.get(reference_id)
                if phase == "while_held" and prior:
                    self.runtime.measurements.verified_lifts[candidate_id] = prior
                return {**identity, "candidate_id": candidate_id}
        return {
            "status": "UNKNOWN",
            "reason": "本轮观测未确认唯一的同一目标",
            "evidence_event": measured["evidence_event"],
        }

    def supporting_view(self, candidate_id, *, try_projection=False):
        """用另一已标定视角补充同一表面，要求点云重叠及外观均支持匹配。"""
        import numpy as np
        from scipy.spatial import cKDTree

        from roz.tools.perception.common.measurement import read_points

        runtime = self.runtime
        measurements = runtime.measurements
        item = measurements.for_planning(candidate_id)
        observed = sample(runtime, candidate_id, require_unique=False)
        cameras = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
        other = next((c for c in cameras["cameras"] if c != observed["camera"]), None)
        if not other:
            return
        measured = self.measure("supporting_view", other, observed["target"], candidate_id)
        if measured["status"] != "PASS":
            return
        original = read_points(runtime, item)
        color = measurements.appearances[candidate_id]
        if color is None:
            return
        tree = cKDTree(original)
        matches = []
        for candidate in measured["candidates"]:
            cid = candidate["candidate_id"]
            appearance = measurements.appearances[cid]
            if not candidate["quality"]["usable_3d"] or appearance is None:
                continue
            color_error = np.abs(color - appearance).sum() / 6
            if color_error > 0.38:
                continue
            points = read_points(runtime, candidate)
            close = (tree.query(points)[0] <= 0.006).mean()
            reverse = (cKDTree(points).query(original)[0] <= 0.006).mean()
            # 两帧密集重合时，腕部阴影允许使用身份核对已有的外观范围。
            required_overlap = 0.80 if color_error > 0.30 else 0.30
            if min(close, reverse) >= required_overlap:
                matches.append((cid, float(close), float(reverse)))
        if not matches and try_projection:
            from roz.functions.geometry.held_projection import measure_held_projection

            # 此处的原候选与另一机位是同一时刻。两向共享实测面可补充分割漏检。
            projected = measure_held_projection(runtime, candidate_id, measured["obs_id"])
            if projected is not None:
                cid = projected["candidates"][0]["candidate_id"]
                matches.append((cid, projected["overlap"], projected["overlap"]))
        if len(matches) == 1:
            cid, forward, reverse = matches[0]
            event = runtime.event(
                "payload_view_match",
                candidate_id=candidate_id,
                supporting_id=cid,
                forward_surface_overlap=forward,
                reverse_surface_overlap=reverse,
            )
            measurements.supporting_views[candidate_id] = cid, event["id"]
            self.note("match_supporting_view", {"status": "PASS", "evidence_event": event["id"]})


def static_destination(runtime, anchor_id, candidate_ids):
    """从新帧寻找原目的地。部分遮挡时可用密集的重叠实测表面确认。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.tools.verification.common.destination_identity import compare_stationary_views
    from roz.tools.perception.common.measurement import read_points

    anchor = sample(runtime, anchor_id, require_unique=False)
    original = runtime.measurements.candidates[anchor_id]
    appearance = runtime.measurements.appearances.get(anchor_id)
    if appearance is None:
        raise ValueError("缺少目的地外观")
    anchor_tree = None
    matches = []
    multiview = {}
    for cid in candidate_ids:
        item = runtime.measurements.for_planning(cid)
        color = runtime.measurements.appearances.get(cid)
        if item["target"] != anchor["target"] or color is None:
            continue
        shift = np.asarray(item["visible_reference"]) - anchor["point"]
        if (
            np.linalg.norm(shift[:2]) <= 0.035
            and abs(shift[2]) <= 0.022
            and np.abs(color - appearance).sum() / 6 <= 0.30
        ):
            matches.append(cid)
            continue
        if anchor_tree is None:
            anchor_points = read_points(runtime, original)
            anchor_tree = cKDTree(anchor_points)
        points = read_points(runtime, item)
        if len(points) >= 64 and (anchor_tree.query(points)[0] <= 0.003).mean() >= 0.95:
            covered = (cKDTree(points).query(anchor_points)[0] <= 0.003).mean()
            if covered >= 0.30:
                matches.append(cid)
                continue
        if np.abs(color - appearance).sum() / 6 <= 0.30:
            matched = compare_stationary_views(runtime, original, item, anchor_points, points)
            if matched is not None:
                matches.append(cid)
                multiview[cid] = matched
    if len(matches) != 1:
        raise ValueError("当前观测未确认唯一的原目的地")
    if matches[0] in multiview:
        runtime.event(
            "destination_cross_view_match",
            anchor_id=anchor_id,
            candidate_id=matches[0],
            **multiview[matches[0]],
        )
    return matches[0]


def pose_from_sample(observed):
    """把本轮相机标定下的末端读数转换为规划工具的基座位姿。"""
    from scipy.spatial.transform import Rotation

    if "rotation" not in observed:
        raise ValueError("缺少基座系末端方向")
    return {
        "frame": "base",
        "position": list(observed["eef"]),
        "quaternion_wxyz": Rotation.from_matrix(observed["rotation"])
        .as_quat(scalar_first=True)
        .tolist(),
    }
