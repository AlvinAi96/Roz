"""保存带场景版本的传感器快照、测量和相互引用。"""

import hashlib
import time
import uuid
from collections import OrderedDict

from roz.records.store import digest


class Sensing:
    def __init__(self, runtime, noise=None):
        self.runtime = runtime
        self.captures = {}
        self.measurements = {}
        self.region_queries = OrderedDict()
        from roz.tools.perception.common.sensor_profile import SensorRandomness

        self.randomness = SensorRandomness(noise)

    def capture(self, camera="agentview", resolution=None):
        runtime = self.runtime
        if not callable(getattr(runtime.backend, "capture_rgbd", None)):
            return {"status": "UNKNOWN", "reason": "backend does not provide calibrated RGB-D"}
        import numpy as np
        from PIL import Image

        if resolution is not None:
            if type(resolution) is not int or resolution not in (256, 512):
                raise ValueError("capture resolution must be 256 or 512")
            if resolution not in getattr(runtime.backend, "capture_resolutions", ()):
                return {
                    "status": "UNKNOWN",
                    "reason": "backend does not support the requested native capture resolution",
                }
            rgb, depth, calibration, sim_time = runtime.backend.capture_rgbd(
                camera, resolution=resolution
            )
        else:
            rgb, depth, calibration, sim_time = runtime.backend.capture_rgbd(camera)
        if runtime.access.sensors == "rgbd":
            depth = self.randomness.apply(depth)
        if not runtime.access.privileged:
            calibration = {
                key: calibration[key]
                for key in (
                    "width",
                    "height",
                    "intrinsics",
                    "T_base_from_camera",
                    "world_position",
                    "world_rotation",
                    "camera_convention",
                    "image_origin",
                    "convention",
                )
                if key in calibration
            }
        capture_id = uuid.uuid4().hex[:16]
        directory = runtime.records.root / "artifacts/sensing" / capture_id
        directory.mkdir(parents=True)
        Image.fromarray(rgb).save(directory / "rgb.png")
        rgbd = runtime.access.sensors == "rgbd"
        if rgbd:
            np.save(directory / "depth_m.npy", depth, allow_pickle=False)
        # A bounded float-depth visualization is only a preview, never the data.
        valid = np.isfinite(depth) & (depth > 0) & (depth < 10.0)
        preview = np.zeros(depth.shape, dtype="uint8")
        if valid.any():
            near, far = np.quantile(depth[valid], [0.02, 0.98])
            preview[valid] = np.clip(
                255 * (1 - (depth[valid] - near) / max(1e-6, far - near)), 0, 255
            ).astype("uint8")
        if rgbd:
            Image.fromarray(preview).save(directory / "depth_preview.png")
        relative = f"artifacts/sensing/{capture_id}"
        metadata = {
            "capture_id": capture_id,
            "obs_id": capture_id,
            "env_step": runtime.sim_step,
            "status": "PASS",
            "camera": camera,
            "scene_revision": runtime.scene_revision,
            "branch": runtime.branch,
            "captured_at": time.time(),
            "simulation_time_s": float(sim_time),
            "calibration": calibration,
            "calibration_sha256": digest(calibration),
            "source": "renderer RGB-D (ideal depth; no object pose)"
            if rgbd
            else "renderer RGB (no depth exposed)",
            "sensor_profile": runtime.access.sensors,
            "depth_noise": self.randomness.profile.public(),
            "artifacts": {
                "rgb": relative + "/rgb.png",
                **(
                    {
                        "depth": relative + "/depth_m.npy",
                        "depth_preview": relative + "/depth_preview.png",
                    }
                    if rgbd
                    else {}
                ),
            },
        }
        proprio = runtime.access.observation(runtime.backend.observe(), runtime.meta["instruction"])
        metadata["proprioception"] = {
            key: proprio[key]
            for key in ("eef", "eef_quaternion_wxyz", "gripper_qpos")
            if key in proprio
        }
        encoders = getattr(runtime.backend, "robot_joint_positions", None)
        if callable(encoders):
            metadata["proprioception"]["robot_encoders"] = encoders()
        if rgbd and not self.randomness.profile.public()["ideal_depth"]:
            metadata["source"] = "renderer RGB + declared synthetic depth error; no object pose"
        metadata["artifacts"]["calibration"] = relative + "/calibration.json"
        runtime.records.artifact(metadata["artifacts"]["calibration"], calibration)
        metadata["sha256"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()
        }
        runtime.records.artifact(relative + "/capture.json", metadata)
        event = runtime.event("rgbd_capture", capture=metadata, frame=metadata["artifacts"]["rgb"])
        entry = {
            "metadata": metadata,
            "rgb": rgb.copy(),
            "depth": depth.copy() if rgbd else None,
            "event": event["id"],
        }
        self.captures[capture_id] = entry
        # Keep bounded live captures; the full raw artifacts stay on disk.
        if len(self.captures) > 32:
            del self.captures[next(iter(self.captures))]
        return {**metadata, "evidence_event": event["id"]}

    def measure(self, capture_id, color="red"):
        runtime = self.runtime
        if runtime.access.sensors != "rgbd":
            return {
                "status": "UNKNOWN",
                "reason": "metric surface measurement requires declared RGB-D sensors",
            }
        capture = self.captures.get(capture_id)
        if capture is None:
            return {"status": "UNKNOWN", "reason": "capture unavailable; acquire a new observation"}
        metadata = capture["metadata"]
        if (
            metadata["scene_revision"] != runtime.scene_revision
            or metadata["branch"] != runtime.branch
        ):
            result = {
                "status": "UNKNOWN",
                "reason": "capture is stale after motion or restore",
                "capture_id": capture_id,
            }
            result["evidence_event"] = runtime.event("measurement_rejected", measurement=result)[
                "id"
            ]
            return result
        import numpy as np
        from PIL import Image

        from roz.tools.perception.common.perception import measure_color

        result, mask, points = measure_color(
            capture["rgb"], capture["depth"], metadata["calibration"], color
        )
        mid = uuid.uuid4().hex[:12]
        relative = f"artifacts/sensing/{capture_id}/{mid}"
        directory = runtime.records.root / relative
        directory.mkdir()
        Image.fromarray(mask.astype("uint8") * 255).save(directory / "mask.png")
        np.save(directory / "points_world.npy", points, allow_pickle=False)
        indices = np.linspace(0, len(points) - 1, min(len(points), 1500), dtype=int)
        runtime.records.artifact(
            relative + "/points_preview.json",
            {
                "points": points[indices].tolist(),
                "total_points": len(points),
                "frame": "world",
                "units": "meters",
            },
        )
        result.update(
            capture_id=capture_id,
            camera=metadata["camera"],
            scene_revision=runtime.scene_revision,
            branch=runtime.branch,
            proprioception=metadata["proprioception"],
            calibration_sha256=metadata["calibration_sha256"],
            capture_evidence_event=capture["event"],
            artifacts={
                "mask": relative + "/mask.png",
                "points_world": relative + "/points_world.npy",
                "points_preview": relative + "/points_preview.json",
                "measurement": relative + "/measurement.json",
            },
        )
        result["sha256"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()
        }
        runtime.records.artifact(relative + "/measurement.json", result)
        result["evidence_event"] = runtime.event("rgbd_measurement", measurement=result)["id"]
        self.measurements[result["evidence_event"]] = result
        capture.setdefault("measurements", {})[color] = result
        return result

    def measure_region(self, capture_id, bbox_xyxy, seed_xy=None):
        """Agent/image-selected ROI; no semantic object or asset identifier."""
        r = self.runtime
        if r.access.sensors != "rgbd":
            return {
                "status": "UNKNOWN",
                "reason": "metric surface measurement requires declared RGB-D sensors",
            }
        capture = self.captures.get(capture_id)
        if capture is None:
            return {"status": "UNKNOWN", "reason": "capture unavailable"}
        metadata = capture["metadata"]
        if metadata["scene_revision"] != r.scene_revision or metadata["branch"] != r.branch:
            return {"status": "UNKNOWN", "reason": "capture is stale after motion or restore"}
        key = (r.branch, r.scene_revision, capture_id, digest([bbox_xyxy, seed_xy]))
        if key in self.region_queries:
            self.region_queries.move_to_end(key)
            return {**self.region_queries[key], "reused_measurement": True}
        from roz.tools.perception.common.perception import measure_region

        result, mask, points = measure_region(
            capture["rgb"], capture["depth"], metadata["calibration"], bbox_xyxy, seed_xy
        )
        import numpy as np
        from PIL import Image

        relative = "artifacts/sensing/" + capture_id + "/" + uuid.uuid4().hex[:12]
        directory = r.records.root / relative
        directory.mkdir()
        Image.fromarray(mask.astype("uint8") * 255).save(directory / "mask.png")
        np.save(directory / "points_world.npy", points, allow_pickle=False)
        indices = np.linspace(0, len(points) - 1, min(len(points), 1500), dtype=int)
        r.records.artifact(
            relative + "/points_preview.json",
            {
                "points": points[indices].tolist(),
                "total_points": len(points),
                "frame": "world",
                "units": "meters",
            },
        )
        result.update(
            capture_id=capture_id,
            camera=metadata["camera"],
            scene_revision=r.scene_revision,
            branch=r.branch,
            proprioception=metadata["proprioception"],
            capture_evidence_event=capture["event"],
            calibration_sha256=metadata["calibration_sha256"],
            artifacts={
                "mask": relative + "/mask.png",
                "points_world": relative + "/points_world.npy",
                "points_preview": relative + "/points_preview.json",
                "measurement": relative + "/measurement.json",
            },
        )
        result["sha256"] = {
            p.name: __import__("hashlib").sha256(p.read_bytes()).hexdigest()
            for p in directory.iterdir()
        }
        r.records.artifact(relative + "/measurement.json", result)
        result["evidence_event"] = r.event("rgbd_measurement", measurement=result)["id"]
        self.measurements[result["evidence_event"]] = result
        capture.setdefault("region_measurements", {})[result["evidence_event"]] = result
        self.region_queries[key] = result
        if len(self.region_queries) > 64:
            self.region_queries.popitem(last=False)
        return result

    def visual_motion(
        self,
        from_event,
        to_event,
        min_translation=0.03,
        relative_tolerance=0.025,
        grasp=False,
        _historical=False,
    ):
        """Evidence of selected visible surfaces following a gripper, not contact truth."""
        import math

        from roz.contracts import Check, Verdict

        for value in (min_translation, relative_tolerance):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError("positive finite visual-motion thresholds required")
        if type(from_event) is not int or type(to_event) is not int or from_event >= to_event:
            raise ValueError("ordered distinct measurement event ids required")
        a, b = self.measurements.get(from_event), self.measurements.get(to_event)
        if a is None or b is None:
            return Check(Verdict.UNKNOWN, "measurement evidence no longer in live sensor history")
        r = self.runtime
        if (
            a.get("branch") != r.branch
            or b.get("branch") != r.branch
            or (not _historical and b["scene_revision"] != r.scene_revision)
            or a["scene_revision"] >= b["scene_revision"]
        ):
            return Check(
                Verdict.UNKNOWN,
                "require ordered motion observations on current branch and a current final capture",
            )
        if a["status"] != "PASS" or b["status"] != "PASS":
            return Check(Verdict.UNKNOWN, "surface quality gates must both PASS")
        pa, pb = a.get("proprioception", {}), b.get("proprioception", {})
        if "eef" not in pa or "eef" not in pb:
            return Check(Verdict.UNKNOWN, "capture-linked eef proprioception unavailable")
        initial = a["surface"]["median_world"]
        final = b["surface"]["median_world"]
        displacement = math.dist(initial, final)
        relative_before = [x - y for x, y in zip(initial, pa["eef"])]
        relative_after = [x - y for x, y in zip(final, pb["eef"])]
        relative_change = math.dist(relative_before, relative_after)
        moved_eef = math.dist(pa["eef"], pb["eef"])
        evidence = {
            "from_event": from_event,
            "to_event": to_event,
            "surface_translation_m": displacement,
            "eef_translation_m": moved_eef,
            "relative_change_m": relative_change,
            "identity": "agent-selected image regions; instance identity is not independently certified",
            "scope": "visible-surface motion consistency estimate; not native attachment/contact or task success",
        }
        if moved_eef < min_translation:
            return Check(
                Verdict.UNKNOWN,
                "insufficient gripper motion for an informative visual test",
                evidence,
            )
        if displacement < min_translation or relative_change > relative_tolerance:
            return Check(
                Verdict.FAIL,
                "observed surface did not follow gripper within declared thresholds",
                evidence,
            )
        if grasp:
            fingers = pb.get("gripper_qpos", [])
            if len(fingers) != 2:
                return Check(
                    Verdict.UNKNOWN, "declared two-finger encoder evidence unavailable", evidence
                )
            gap = abs(fingers[0] - fingers[1])
            evidence["finger_joint_separation_m"] = gap
            if not 0.004 < gap < 0.075:
                return Check(
                    Verdict.UNKNOWN,
                    "fully open/closed fingers do not establish an obstructed grasp",
                    evidence,
                )
        return Check(
            Verdict.PASS,
            "selected visible surface followed gripper across charged motion",
            evidence,
        )

    def triangulate(self, capture_id_a, pixel_xy_a, capture_id_b, pixel_xy_b):
        from roz.functions.geometry.stereo import triangulate

        a, b = self.captures.get(capture_id_a), self.captures.get(capture_id_b)
        if a is None or b is None:
            return {"status": "UNKNOWN", "reason": "both RGB captures must be available"}
        r = self.runtime
        if any(
            c["metadata"]["scene_revision"] != r.scene_revision
            or c["metadata"]["branch"] != r.branch
            for c in (a, b)
        ):
            return {
                "status": "UNKNOWN",
                "reason": "stereo captures must be current on the same branch; reacquire after motion",
            }
        result = triangulate(
            a["metadata"]["calibration"], pixel_xy_a, b["metadata"]["calibration"], pixel_xy_b
        )
        point = result["point_world"]
        result.update(
            scene_revision=r.scene_revision,
            branch=r.branch,
            capture_ids=[capture_id_a, capture_id_b],
            selected_pixels=[pixel_xy_a, pixel_xy_b],
            proprioception=a["metadata"]["proprioception"],
            surface={
                "median_world": point,
                "visible_aabb_min": point,
                "visible_aabb_max": point,
                "dimensions_lower_bound": [0.0, 0.0, 0.0],
                "interpretation": "matched feature point; no object-volume estimate",
            },
        )
        relative = (
            "artifacts/sensing/" + capture_id_a + "/stereo-" + uuid.uuid4().hex[:12] + ".json"
        )
        result["artifacts"] = {"measurement": relative}
        r.records.artifact(relative, result)
        result["evidence_event"] = r.event("rgbd_measurement", measurement=result)["id"]
        self.measurements[result["evidence_event"]] = result
        return result

    def visual_drop(self, grasp_from_event, grasp_to_event, current_event, relative_tolerance=0.03):
        import math

        from roz.contracts import Check, Verdict

        previous = self.visual_motion(
            grasp_from_event, grasp_to_event, grasp=True, _historical=True
        )
        if previous.status != Verdict.PASS:
            return Check(
                Verdict.UNKNOWN,
                "an informative earlier visual grasp estimate is required",
                {"earlier_estimate": previous.json()},
            )
        b, c = self.measurements.get(grasp_to_event), self.measurements.get(current_event)
        if (
            c is None
            or type(current_event) is not int
            or current_event <= grasp_to_event
            or c.get("branch") != self.runtime.branch
            or c["scene_revision"] != self.runtime.scene_revision
            or c["scene_revision"] <= b["scene_revision"]
            or c["status"] != "PASS"
        ):
            return Check(
                Verdict.UNKNOWN, "current comparable surface evidence after movement is required"
            )
        if (
            isinstance(relative_tolerance, bool)
            or not isinstance(relative_tolerance, (int, float))
            or not math.isfinite(relative_tolerance)
            or relative_tolerance <= 0
        ):
            raise ValueError("positive finite drop threshold required")
        if "eef" not in c.get("proprioception", {}):
            return Check(Verdict.UNKNOWN, "current eef proprioception unavailable")
        before = [x - y for x, y in zip(b["surface"]["median_world"], b["proprioception"]["eef"])]
        after = [x - y for x, y in zip(c["surface"]["median_world"], c["proprioception"]["eef"])]
        delta = math.dist(before, after)
        return Check(
            Verdict.PASS if delta > relative_tolerance else Verdict.FAIL,
            "observed relative surface motion exceeds drop threshold"
            if delta > relative_tolerance
            else "no observed loss of following",
            {
                "grasp_from_event": grasp_from_event,
                "grasp_to_event": grasp_to_event,
                "current_event": current_event,
                "relative_change_m": delta,
                "scope": "visual loss-of-following estimate; selected-region identity/contact not native-certified",
            },
        )

    def visual_relation(
        self, object_event, reference_event, relation="above_visible_surface", tolerance=0.02
    ):
        import math

        from roz.contracts import Check, Verdict

        if relation not in ("above_visible_surface", "near_visible_surface", "within_visible_aabb"):
            raise ValueError("unsupported visible-surface relation")
        if (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or tolerance < 0
        ):
            raise ValueError("nonnegative finite relation tolerance required")
        if type(object_event) is not int or type(reference_event) is not int:
            raise ValueError("measurement event ids must be integers")
        a, b = self.measurements.get(object_event), self.measurements.get(reference_event)
        if a is None or b is None:
            return Check(Verdict.UNKNOWN, "surface evidence unavailable")
        if any(
            m["status"] != "PASS"
            or m.get("branch") != self.runtime.branch
            or m["scene_revision"] != self.runtime.scene_revision
            for m in (a, b)
        ):
            return Check(
                Verdict.UNKNOWN,
                "both surface measurements must be current PASS evidence on this branch",
            )
        sa, sb = a["surface"], b["surface"]
        lo, hi = sb["visible_aabb_min"], sb["visible_aabb_max"]
        if any(hi[i] - lo[i] < 0.005 for i in range(2)):
            return Check(Verdict.UNKNOWN, "insufficient lateral reference extent")
        xy = all(lo[i] - tolerance <= sa["median_world"][i] <= hi[i] + tolerance for i in range(2))
        gap = sa["visible_aabb_min"][2] - hi[2]
        if relation == "above_visible_surface":
            ok = xy and gap >= -tolerance
        elif relation == "near_visible_surface":
            ok = xy and abs(gap) <= tolerance
        else:
            if hi[2] - lo[2] < 0.005:
                return Check(
                    Verdict.UNKNOWN, "visible reference does not establish a volume extent"
                )
            ok = all(
                lo[i] - tolerance <= sa["visible_aabb_min"][i]
                and sa["visible_aabb_max"][i] <= hi[i] + tolerance
                for i in range(3)
            )
        return Check(
            Verdict.PASS if ok else Verdict.FAIL,
            "measured visible-surface relation",
            {
                "object_event": object_event,
                "reference_event": reference_event,
                "relation": relation,
                "vertical_surface_gap_m": gap,
                "scope": "partial visible geometry only; not full-object containment, support/contact or native task success",
            },
        )

    def region_check(self, measurement_event):
        from roz.contracts import Check, Verdict

        if type(measurement_event) is not int:
            raise ValueError("measurement event must be an integer")
        r = self.runtime
        result = self.measurements.get(measurement_event)
        if result is not None:
            if result["scene_revision"] != r.scene_revision or result["branch"] != r.branch:
                return Check(Verdict.UNKNOWN, "ROI measurement stale after motion/restore")
            return Check(Verdict(result["status"]), result["reason"], result)
        return Check(Verdict.NOT_CHECKED, "ROI measurement unavailable")

    def check(self, camera="agentview", color="red"):
        from roz.contracts import Check, Verdict

        runtime = self.runtime
        for capture in reversed(list(self.captures.values())):
            metadata = capture["metadata"]
            if metadata["camera"] != camera:
                continue
            measured = capture.get("measurements", {}).get(color)
            if measured is None:
                continue
            if (
                metadata["scene_revision"] != runtime.scene_revision
                or metadata["branch"] != runtime.branch
            ):
                return Check(
                    Verdict.UNKNOWN,
                    "measurement is stale after motion or restore",
                    {"capture_id": metadata["capture_id"]},
                )
            return Check(Verdict(measured["status"]), measured["reason"], measured)
        return Check(Verdict.NOT_CHECKED, "no matching RGB-D measurement has been made")
