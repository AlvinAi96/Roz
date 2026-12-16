"""在原位试抬被净空余量拦停时，验证短上撤和后续试抬。"""


def retry_from_clearance(address, model, target, profile, runtime):
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    from roz.tools.approach import vertical_path
    from roz.tools.payload import attach_payload
    from roz.tools.payload_clearance import trial_retreat
    from roz.tools.planning import plan_joint_path
    from roz.tools.pose_ik import inverse_kinematics

    if not (profile.get("supporting_view_event") or profile.get("pre_contact_supporting_id")):
        return None
    if not profile.get("convex_hull"):
        points = np.asarray(profile["points_gripper_m"])
        try:
            hull = ConvexHull(points)
        except QhullError:
            return None
        profile = {**profile, "convex_hull": {
            "vertices": points[hull.vertices].tolist(), "planes": hull.equations.tolist(),
            "margin_m": 0.006,
        }}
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
    retreat = plan_joint_path(model, retreat_ik["joints"], guard=runtime.guard,
                              resolution=0.004, iterations=0)
    held.clearance = None
    if retreat["status"] != "PASS" or model.collisions(retreat_ik["joints"]):
        return None
    raised = np.asarray(target["position"]) + np.r_[offset[:2], 0.0]
    lift_pose = {**target, "position": raised.tolist()}
    lift = vertical_path(address, model, lift_pose, runtime.guard,
                         start_joints=retreat_ik["joints"], lift=True)
    if lift["status"] != "PASS":
        return None
    plan = {
        **lift, "method": "持物短上撤后竖直试抬", "payload_clearance": clearance,
        "waypoints": retreat["waypoints"] + lift["waypoints"][1:],
        "collision_checks": retreat["collision_checks"] + lift["collision_checks"],
    }
    return plan, lift_pose, profile
