"""只试算双臂轨迹。"""


def preview(control, candidates):
    """仅做双臂路径预检，不执行动作，也不把可达当作无碰撞。"""
    if not 1 <= len(candidates) <= 4:
        raise ValueError("提供一至四组候选")
    results = []
    for pair in candidates:
        try:
            targets = {s: pair.get(s, []) for s in control.arms}
            path = control.plan(targets)
            result = {"waypoints": len(path)}
            if jaws := control.planned_jaws(path[-1], targets):
                result["jaw"] = jaws
            results.append(result)
        except ValueError as exc:
            results.append({"rejected": str(exc)})
    return results
