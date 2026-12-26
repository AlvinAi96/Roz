"""在原位试抬被净空余量拦停时，验证短上撤和后续试抬。"""


def retry_from_clearance(address, model, target, profile, runtime):
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    from roz.tools.planning.single.approach import vertical_path
    from roz.functions.geometry.payload import attach_payload
    from roz.tools.planning.single.payload_clearance import trial_retreat
    from roz.tools.planning.common.joint_path import plan_joint_path
    from roz.functions.kinematics.pose_ik import inverse_kinematics

    if not (profile.get("supporting_view_event") or profile.get("pre_contact_supporting_id")):
        return None
    if not profile.get("convex_hull"):
        points = np.asarray(profile["points_gripper_m"])
        try:
            hull = ConvexHull(points)
        except QhullError:
            return None
        profile = {
            **profile,
            "convex_hull": {
                "vertices": points[hull.vertices].tolist(),
                "planes": hull.equations.tolist(),
                "margin_m": 0.006,
            },
        }
    profile = {**profile, "trial_retreat": True}
    try:
        held = attach_payload(model, profile, profile["opening_m"], runtime)
    except ValueError:
        return None
    clearance = trial_retreat(held)
    if clearance is None:
        return None
    hardware = model.hardware
    world_offset = np.asarray(clearance["direction"]) * clearance["distance_m"]
    axes = hardware.data.xmat[1].reshape(3, 3)
    offset = world_offset @ axes
    initial = (np.asarray(clearance["position"]) - hardware.data.xpos[1]) @ axes
    retreat_pose = {**target, "position": (initial + offset).tolist()}
    retreat_ik = inverse_kinematics(address, hardware, retreat_pose)
    if retreat_ik["status"] != "PASS":
        return None
    held.clearance = clearance
    retreat = plan_joint_path(
        model, retreat_ik["joints"], guard=runtime.guard, resolution=0.004, iterations=0
    )
    held.clearance = None
    if retreat["status"] != "PASS" or model.collisions(retreat_ik["joints"]):
        return None
    raised = np.asarray(target["position"]) + np.r_[offset[:2], 0.0]
    lift_pose = {**target, "position": raised.tolist()}
    lift = vertical_path(
        address, model, lift_pose, runtime.guard, start_joints=retreat_ik["joints"], lift=True
    )
    if lift["status"] != "PASS":
        return None
    plan = {
        **lift,
        "method": "持物短上撤后竖直试抬",
        "payload_clearance": clearance,
        "clearance_waypoints": len(retreat["waypoints"]) - 1,
        "waypoints": retreat["waypoints"] + lift["waypoints"][1:],
        "collision_checks": retreat["collision_checks"] + lift["collision_checks"],
    }
    return plan, lift_pose, profile


def resume_trial(state, target_id, candidate_id, camera, target, plan, moved):
    """短撤已经移动但尚未抬够时，以新帧重建包络并再规划一次。"""
    from roz.functions.evidence.evidence import sample
    from roz.functions.evidence.manipulation_evidence import pose_from_sample
    from roz.functions.geometry.surface_payload import surface_payload_profile

    clearance = plan.get("payload_clearance") or {}
    contacts = moved.get("contacts") or ()
    actual = (moved.get("actual") or {}).get("eef")
    remaining = min(state.remaining(), 130 - moved.get("actual_steps", 0))
    if (
        not clearance.get("trial_retreat")
        or not contacts
        or not actual
        or any(c.get("source") != "随动包络与实测障碍相交" for c in contacts)
        or not 0 < actual[2] - clearance["position"][2] < 0.025
        or remaining < 25
    ):
        return moved
    runtime = state.runtime
    current = state.match(
        target_id, candidate_id, "before_grasp", camera, target, alternate_view=True
    )
    if current["status"] != "PASS":
        return moved
    selected = current["candidate_id"]
    state.supporting_view(selected)
    try:
        profile = surface_payload_profile(
            runtime, runtime.motion._model(), selected, trial_evidence=current["evidence_event"]
        )
        pose = pose_from_sample(sample(runtime, selected, require_unique=False))
        correspondence = retreat_correspondence(
            runtime, candidate_id, selected, plan["held_profile"]
        )
    except (OSError, ValueError):
        return moved
    if correspondence is not None:
        profile = registered_trial_envelope(profile, correspondence)
    pose["position"][2] = plan["target_pose"]["position"][2]
    second = state.note("trial_lift_recheck", runtime.sensor_motion.plan_trial_lift(pose, profile))
    if second["status"] != "PASS":
        return moved
    return state.move("trial_lift_recheck", second, 1, remaining)


def registered_trial_envelope(profile, correspondence):
    """对已复核随动的前后表面取并集，恢复当下被遮挡的已测边界。"""
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    fresh = profile["points_gripper_m"]
    points = np.asarray(fresh + correspondence["surface_gripper_m"])
    profile = {**profile, "trial_motion_evidence": correspondence}
    try:
        hull = ConvexHull(points)
    except QhullError:
        return profile
    return {
        **profile,
        "points_gripper_m": points.tolist(),
        "observed_sample_indices": list(range(len(fresh))),
        "convex_hull": {
            "vertices": points[hull.vertices].tolist(),
            "planes": hull.equations.tolist(),
            "margin_m": 0.006,
        },
    }


def retreat_correspondence(runtime, before_id, after_id, initial_profile):
    """核对实测物面和夹爪同步平移，只用于续接试抬的障碍归属。"""
    import numpy as np
    from scipy.spatial import cKDTree

    from roz.functions.evidence.evidence import sample
    from roz.tools.perception.common.measurement import read_points

    ids = before_id, after_id
    before, after = (sample(runtime, cid, require_unique=False) for cid in ids)
    displacement = float(np.linalg.norm(np.subtract(after["eef"], before["eef"])))
    if (
        displacement < 0.015
        or abs(after["opening"] - before["opening"]) > 0.003
        or "rotation" not in before
        or "rotation" not in after
        or np.linalg.norm(
            np.subtract(after["point"], before["point"]) - np.subtract(after["eef"], before["eef"])
        )
        > 0.008
    ):
        return None
    clouds = [
        (read_points(runtime, runtime.measurements.candidates[cid]) - obs["eef"])
        @ np.asarray(obs["rotation"])
        for cid, obs in zip(ids, (before, after), strict=True)
    ]
    a, b = clouds
    if min(len(a), len(b)) < 64:
        return None
    overlap = float(
        min((cKDTree(a).query(b)[0] <= 0.004).mean(), (cKDTree(b).query(a)[0] <= 0.004).mean())
    )
    if overlap < 0.80:
        return None
    return {
        "before_obs_id": before["obs_id"],
        "surface_gripper_m": initial_profile["points_gripper_m"],
        "displacement_m": displacement,
        "surface_overlap": overlap,
    }


def visual_trial_lift(state, target_id, candidate_id, camera, target, target_pose, profile):
    """低幅试抬后必须看到物体随动，才重新核对剩余路径。"""
    from roz.functions.evidence.evidence import sample
    from roz.functions.evidence.manipulation_evidence import pose_from_sample
    from roz.functions.geometry.surface_payload import surface_payload_profile

    runtime = state.runtime
    short = {
        **target_pose,
        "position": [*target_pose["position"][:2], target_pose["position"][2] - 0.041],
    }
    probe = state.note(
        "visual_lift_plan", runtime.sensor_motion.plan_visual_trial_lift(short, profile)
    )
    if probe["status"] != "PASS":
        return probe, probe
    moved = state.move("visual_lift", probe, 1, 55)
    if not moved.get("actual_steps"):
        return probe, moved
    current = state.match(
        target_id,
        candidate_id,
        "before_grasp",
        camera,
        target,
        alternate_view=True,
        prompt_fallback=True,
    )
    if current["status"] != "PASS":
        return probe, current
    candidate = current["candidate_id"]
    correspondence = retreat_correspondence(runtime, candidate_id, candidate, profile)
    if correspondence is None:
        return probe, dict(status="UNKNOWN", reason="短试抬后没有足够的物体同步移动证据")
    from roz.tools.verification.common.grasp_check import record_visual_probe

    proof = record_visual_probe(runtime, candidate_id, candidate)
    if proof is not None:
        return probe, {**moved, "visual_probe_candidate_id": candidate, "visual_probe_event": proof}
    state.supporting_view(candidate, try_projection=True)
    try:
        new = surface_payload_profile(
            runtime,
            runtime.motion._model(),
            candidate,
            trial_evidence=current["evidence_event"],
        )
    except (OSError, ValueError) as exc:
        return probe, dict(status="UNKNOWN", reason=str(exc))
    new = registered_trial_envelope(new, correspondence)
    updated = pose_from_sample(sample(runtime, candidate, require_unique=False))
    updated["position"][2] = target_pose["position"][2]
    lift = state.note(
        "visual_lift_continue_plan", runtime.sensor_motion.plan_trial_lift(updated, new)
    )
    if lift["status"] == "PASS":
        return lift, state.move("visual_lift_continue", lift, 1, 75)
    if not lift.get("contacts") or any(
        contact.get("source") != "随动包络与实测障碍相交" for contact in lift["contacts"]
    ):
        return lift, lift
    # 已在现时图像中核对同一物体随动。第二段仍在观测位置重新生成有限的试抬。
    step = pose_from_sample(sample(runtime, candidate, require_unique=False))
    step["position"][2] += 0.019
    second = state.note(
        "visual_lift_second_plan", runtime.sensor_motion.plan_visual_trial_lift(step, new)
    )
    if second["status"] != "PASS":
        return second, second
    return second, state.move("visual_lift_second", second, 1, 55)
