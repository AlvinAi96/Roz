"""旋转误差与数值逆运动学。"""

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
