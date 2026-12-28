"""只试算双臂轨迹。"""


def check_candidates(candidates):
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 4:
        raise ValueError("提供一至四组候选")
    if not all(isinstance(pair, dict) and pair for pair in candidates):
        raise ValueError("每组候选须给出手臂目标")


def preview(control, candidates, *, route=None):
    """仅做双臂路径预检，不执行动作，也不把可达当作无碰撞。"""
    check_candidates(candidates)
    results = []
    for pair in candidates:
        try:
            targets = {s: pair.get(s, []) for s in control.arms}
            path = control.plan(targets)
            via = None
            if route:
                path, notice, via = route(targets, path)
                if notice:
                    results.append({"rejected": notice.public()})
                    continue
            result = {"waypoints": len(path)}
            if via is not None:
                result["via_xyz"] = via
            if jaws := control.planned_jaws(path[-1], targets):
                result["jaw"] = jaws
            results.append(result)
        except ValueError as exc:
            results.append({"rejected": str(exc)})
    return results


def public_steps(info):
    """宿主与策略的两端只复制预检约定的字段。"""
    fields = (
        "status",
        "arm",
        "dip_mm",
        "detour_mm",
        "wrist_overlap",
        "planned",
        "arm_steps",
        "grip_steps",
        "prefix_steps",
        "via_departure",
    )
    return {key: info[key] for key in fields if key in info}


def preview_steps(plan, candidates):
    """独立试算分段控制器的候选。只报告成本、检查范围和拒绝原因。"""
    check_candidates(candidates)
    results = []
    for target in candidates:
        prefix, info = plan(target)
        result = public_steps(info)
        if prefix:
            result["prefix_steps"] = len(prefix)
        results.append(result)
    return results
