"""在同一持物障碍图上检查抬升、横移和下降组成的路线。"""


def elevated_path(address, model, goal, target_pose, guard):
    import numpy as np

    from roz.tools.planning.common.joint_path import plan_joint_path
    from roz.functions.kinematics.pose_ik import inverse_kinematics, world_target

    hardware = model.hardware
    start_position, start_rotation, _ = hardware.evaluate(model.current_q)
    goal_position, _, _ = world_target(hardware, target_pose)
    base = hardware.data.xmat[1].reshape(3, 3)
    origin = hardware.data.xpos[1]
    orientation = np.empty(4)
    hardware.mj.mju_mat2Quat(orientation, (base.T @ start_rotation).ravel())
    held = model.world.held if model.world is not None else None
    object_extent = np.clip(held.radius, 0.06, 0.12) if held is not None else 0.08
    low = max(start_position[2], goal_position[2])
    attempts = []
    for height in (low + object_extent, low + object_extent + 0.055):
        guard()
        knots = [model.current_q]
        for point in (start_position, goal_position):
            world = np.array([*point[:2], height])
            result = inverse_kinematics(
                address,
                hardware,
                {
                    "frame": "base",
                    "position": (base.T @ (world - origin)).tolist(),
                    "quaternion_wxyz": orientation.tolist(),
                },
                start=np.asarray(knots[-1]).tolist(),
            )
            if result["status"] != "PASS":
                attempts.append(result["reason"])
                break
            knots.append(result["joints"])
        if len(knots) != 3:
            continue
        knots.append(goal)
        waypoints = [model.current_q.tolist()]
        checks = 0
        for start, end in zip(knots, knots[1:]):
            section = plan_joint_path(model, end, guard=guard, iterations=0, start=start)
            if section["status"] != "PASS":
                attempts.append(section["reason"])
                break
            checks += section["collision_checks"]
            waypoints.extend(section["waypoints"][1:])
        else:
            method = (
                "checked elevated carry"
                if getattr(model, "check_collisions", True)
                else "elevated carry"
            )
            return dict(
                status="PASS",
                method=method,
                waypoints=waypoints,
                collision_checks=checks,
                transit_height_world_m=float(height),
            )
    return dict(status="UNKNOWN", reason="两条抬高候选均无已验证净空", route_rejections=attempts)
