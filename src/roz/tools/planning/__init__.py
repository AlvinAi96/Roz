"""数值逆解与采样关节轨迹。返回可行性和采样证据。"""

import math


def rotation_error(current, target):
    import numpy as np

    relative = target @ current.T
    cosine = float(np.clip((np.trace(relative) - 1) / 2, -1, 1))
    angle = math.acos(cosine)
    if angle < 1e-7:
        return np.zeros(3)
    if math.pi - angle < 1e-5:
        values, vectors = np.linalg.eigh((relative + relative.T) / 2)
        axis = vectors[:, int(np.argmax(values))]
        return axis * angle
    axis = np.array(
        [
            relative[2, 1] - relative[1, 2],
            relative[0, 2] - relative[2, 0],
            relative[1, 0] - relative[0, 1],
        ]
    )
    return axis * angle / (2 * math.sin(angle))


def solve_ik(model, position, rotation, guard=lambda: None, iterations=180, restarts=4):
    import numpy as np

    position, rotation = np.asarray(position, dtype=float), np.asarray(rotation, dtype=float)
    lo, hi = np.asarray(model.limits).T
    rng = np.random.default_rng(0)
    best = None
    rejected_goals = []
    for restart in range(restarts):
        q = np.array(model.current_q, copy=True) if restart == 0 else rng.uniform(lo, hi)
        for iteration in range(iterations):
            guard()
            actual, orientation, jacobian = model.evaluate(q)
            pos_error = position - actual
            angle_error = rotation_error(orientation, rotation)
            cost = float(np.linalg.norm(pos_error) + 0.2 * np.linalg.norm(angle_error))
            if best is None or cost < best[0]:
                best = (
                    cost,
                    q.copy(),
                    float(np.linalg.norm(pos_error)),
                    float(np.linalg.norm(angle_error)),
                )
            if np.linalg.norm(pos_error) <= 0.003 and np.linalg.norm(angle_error) <= 0.035:
                contacts = model.collisions(q)
                if not contacts:
                    return {
                        "status": "PASS",
                        "reason": "IK converged and goal contact check passed",
                        "joints": q.tolist(),
                        "position_error_m": float(np.linalg.norm(pos_error)),
                        "orientation_error_rad": float(np.linalg.norm(angle_error)),
                        "iterations": restart * iterations + iteration + 1,
                    }
                rejected_goals.append(
                    {
                        "position_error_m": float(np.linalg.norm(pos_error)),
                        "orientation_error_rad": float(np.linalg.norm(angle_error)),
                        "contacts": contacts,
                    }
                )
                break
            weights = np.array([1.0, 1.0, 1.0, 0.2, 0.2, 0.2])
            j = jacobian * weights[:, None]
            error = np.concatenate((pos_error, angle_error)) * weights
            dq = j.T @ np.linalg.solve(j @ j.T + np.eye(6) * 0.001, error)
            q = np.clip(q + np.clip(dq, -0.15, 0.15), lo, hi)
    return {
        "status": "UNKNOWN",
        "reason": "IK search exhausted; reachability not disproven",
        "best_position_error_m": best[2],
        "best_orientation_error_rad": best[3],
        "converged_goals_rejected_for_contact": rejected_goals,
    }


def plan_joint_path(
    model, goal, guard=lambda: None, resolution=0.04, iterations=500, seed=0, *, start=None,
    sample_cache=None,
):
    """Direct interpolation followed by bidirectional RRT-Connect.

    Collision checking covers sampled configurations and native enabled contact
    pairs only. PASS is not a continuous swept-volume certificate.
    """
    import numpy as np

    start = np.array(model.current_q if start is None else start, dtype=float)
    goal = np.asarray(goal, dtype=float)
    limits = np.asarray(model.limits)
    if start.shape != model.current_q.shape or goal.shape != start.shape or not (
        np.isfinite(start).all() and np.isfinite(goal).all()
    ):
        raise ValueError("goal joint vector must have matching finite values")
    if (start < limits[:, 0]).any() or (start > limits[:, 1]).any():
        return {"status": "FAIL", "reason": "start violates joint limits"}
    if (goal < limits[:, 0]).any() or (goal > limits[:, 1]).any():
        return {"status": "FAIL", "reason": "goal violates joint limits"}
    if not getattr(model, "check_collisions", True):
        guard()
        count = max(1, int(np.ceil(np.max(np.abs(goal - start)) / resolution)))
        return dict(
            status="PASS", waypoints=np.linspace(start, goal, count + 1).tolist(),
            method="joint interpolation", collision_checks=0,
        )
    checks = 0

    def collision(q):
        nonlocal checks
        guard()
        checks += 1
        return model.collisions(q)

    for label, q in (("start", start), ("goal", goal)):
        contacts = collision(q)
        if contacts:
            return {
                "status": "FAIL",
                "reason": label + " configuration is in collision",
                "collision_endpoint": label,
                "contacts": contacts,
            }

    def blocked(q):
        nonlocal checks
        if sample_cache is None:
            return bool(collision(q))
        # 只复用完全相同的采样位姿。起点和终点仍生成完整碰撞回执。
        key = q.tobytes()
        cached = sample_cache.get(key)
        if cached is not None:
            guard()
            checks += 1
            return cached
        blocked_now = bool(collision(q))
        if len(sample_cache) < 8192:
            sample_cache[key] = blocked_now
        return blocked_now

    def edge(a, b):
        count = max(1, int(np.ceil(np.max(np.abs(b - a)) / resolution)))
        for weight in np.linspace(0, 1, count + 1)[1:]:
            if blocked(a + (b - a) * weight):
                return False
        return True

    if edge(start, goal):
        path, method = [start, goal], "direct interpolation"
    else:
        rng = np.random.default_rng(seed)
        left, right = [(start, -1)], [(goal, -1)]
        left_is_start = True
        path = None

        def extend(tree, target):
            nearest = min(
                range(len(tree)), key=lambda i: float(np.linalg.norm(tree[i][0] - target))
            )
            diff = target - tree[nearest][0]
            distance = float(np.linalg.norm(diff))
            q = target.copy() if distance <= 0.2 else tree[nearest][0] + diff * (0.2 / distance)
            if not edge(tree[nearest][0], q):
                return None, False
            tree.append((q, nearest))
            return len(tree) - 1, distance <= 0.2

        def trace(tree, index):
            result = []
            while index >= 0:
                q, parent = tree[index]
                result.append(q)
                index = parent
            return list(reversed(result))

        for iteration in range(iterations):
            target = right[0][0] if iteration % 5 == 0 else rng.uniform(limits[:, 0], limits[:, 1])
            li, _ = extend(left, target)
            if li is not None:
                for _ in range(100):
                    ri, reached = extend(right, left[li][0])
                    if ri is None:
                        break
                    if reached:
                        a, b = trace(left, li), trace(right, ri)
                        path = a + list(reversed(b))[1:]
                        if not left_is_start:
                            path = list(reversed(path))
                        break
            if path is not None:
                break
            left, right = right, left
            left_is_start = not left_is_start
        method = "RRT-Connect"
    if path is None:
        return {
            "status": "UNKNOWN",
            "reason": "path search exhausted; no infeasibility proof",
            "collision_checks": checks,
        }
    # Densify even RRT edges for both replayable inspection and tracking.
    dense = [path[0].tolist()]
    for a, b in zip(path, path[1:]):
        count = max(1, int(np.ceil(np.max(np.abs(b - a)) / resolution)))
        dense.extend((a + (b - a) * w).tolist() for w in np.linspace(0, 1, count + 1)[1:])
    return {
        "status": "PASS",
        "reason": "sampled path passes native contact checks",
        "method": method,
        "waypoints": dense,
        "resolution_rad": resolution,
        "collision_checks": checks,
        "scope": "sampled configurations; model-enabled pairs; no continuous clearance guarantee",
    }
