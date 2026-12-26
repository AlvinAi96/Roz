"""视觉复核后，在有限的空爪下探中处理指尖余量预警。"""

import math

from roz.functions.evidence.evidence import sample

MAX_SLICE_M = 0.010
MAX_RESUME_M = 0.055
MAX_VISUAL_DRIFT_M = 0.007


def margin_only_warning(result):
    """只有模型仍有正间距的夹指预警可以进入补拍流程。"""
    contacts = result.get("contacts", ())
    return bool(contacts) and all(
        item.get("source") == "RGB-D 占用体素内实测点"
        and item.get("robot_geom", "").startswith("gripper0_finger")
        and 0 <= item.get("penetration_m", math.inf) <= min(0.001, item.get("uncertainty_m", 0))
        for item in contacts
    )


def resume_visual_descent(state, target_id, candidate_id, plan, stopped, camera, target):
    """同一抓取已实际停止后，沿原下降轴分段测量和续接。"""
    import numpy as np

    from roz.tools.planning.single.approach import descent_sensor_contact, recheck_contact
    from roz.functions.evidence.manipulation_evidence import pose_from_sample
    from roz.tools.perception.common.target_identity import (
        maximum_gripper_opening,
        verified_samples,
    )

    if not descent_sensor_contact(plan, stopped) or not margin_only_warning(stopped):
        return stopped, plan, candidate_id
    runtime = state.runtime
    if (
        stopped.get("scene_revision") != runtime.scene_revision
        or stopped.get("branch") != runtime.branch
        or plan["target_pose"].get("frame") != "base"
        or runtime.motion.last_execution.get("plan_id") != plan["plan_id"]
    ):
        return stopped, plan, candidate_id

    intended = np.asarray(plan["target_pose"]["position"])
    anchor = None
    resolutions = getattr(runtime.backend, "capture_resolutions", ())
    result = stopped
    latest = plan
    maximum = maximum_gripper_opening(runtime)
    for _ in range(math.ceil(MAX_RESUME_M / MAX_SLICE_M) + 1):
        if state.remaining() < 12:
            break
        visual = state.match(
            target_id,
            candidate_id,
            "before_grasp",
            camera,
            target,
            resolution=max(resolutions, default=None),
            alternate_view=True,
        )
        if visual["status"] != "PASS":
            return visual, latest, candidate_id
        candidate_id = visual["candidate_id"]
        observed = sample(runtime, candidate_id, require_unique=False)
        if maximum is None or observed["opening"] < maximum - 0.005:
            return {"status": "UNKNOWN", "reason": "视觉续接需确认夹爪仍全开"}, latest, candidate_id
        center = np.asarray(observed["point"])
        if anchor is None:
            anchor = center
        if np.linalg.norm(center - anchor) > MAX_VISUAL_DRIFT_M:
            return {"status": "UNKNOWN", "reason": "目标移动，停止短下探"}, latest, candidate_id
        pose = pose_from_sample(observed)
        remaining = pose["position"][2] - intended[2]
        if (
            np.linalg.norm(np.subtract(pose["position"][:2], intended[:2])) > 0.008
            or remaining > MAX_RESUME_M
        ):
            break
        if latest is not plan and abs(remaining) <= 0.003:
            return result, latest, candidate_id
        if remaining <= 0:
            break
        try:
            reference = plan["contact_region"]
            verified_samples(
                runtime,
                target_id,
                {reference["candidate_id"]: "before_grasp", candidate_id: "before_grasp"},
            )
            region = recheck_contact(runtime, reference, candidate_id, plan["target_pose"])
        except (OSError, KeyError, ValueError) as exc:
            return {"status": "UNKNOWN", "reason": str(exc)}, latest, candidate_id
        pose["position"][2] = max(float(intended[2]), pose["position"][2] - MAX_SLICE_M)
        region["visual_jaw_margin_probe"] = True
        runtime.sensor_motion.capture_current(finest=True)
        latest = state.note(
            "visual_descent_plan",
            runtime.sensor_motion._plan(
                None, target_pose=pose, checked_region=region, straight=True
            ),
        )
        if latest["status"] != "PASS":
            return latest, plan, candidate_id
        result = state.move("visual_descent_step", latest, -1, 38)
        if result["status"] != "PASS":
            return result, latest, candidate_id
    return {"status": "UNKNOWN", "reason": "短下探预算内尚未到夹取位置"}, latest, candidate_id
