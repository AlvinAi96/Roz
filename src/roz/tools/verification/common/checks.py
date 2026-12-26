"""统一分发传感器、轨迹及环境谓词，权限裁剪由会话的访问策略负责。"""


def evaluate(session, predicate):
    """只根据指定证据做一次判断，证据不足由对应工具返回 UNKNOWN。"""
    if predicate.get("kind") in (
        "grasp_check",
        "place_check",
        "target_identity",
        "visual_progress",
    ):
        from roz.contracts import Check, Verdict

        result = session.measurements.outcomes.get(predicate["kind"])
        if result is None:
            return Check(Verdict.NOT_CHECKED, "当前程序尚未执行该观测检查")
        if result["revision"] != session.scene_revision or result["branch"] != session.branch:
            return Check(Verdict.UNKNOWN, "检查后发生了运动或恢复")
        for field in ("target_id", "phase"):
            if field in predicate and predicate[field] != result.get(field):
                return Check(Verdict.UNKNOWN, "目标或核对阶段与条件声明不一致")
        return Check(Verdict(result["status"]), result["reason"], result)
    if predicate.get("kind") == "visual_relative_motion":
        from roz.tools.verification.common.visual_progress import relative_motion

        check = relative_motion(session, predicate)
        session.measurements.outcomes["visual_progress"] = {
            **check.json(),
            "branch": session.branch,
            "revision": session.scene_revision,
        }
        return check
    if predicate.get("kind") == "not_declared":
        from roz.contracts import Check, Verdict

        return Check(Verdict.NOT_CHECKED, "脚本没有声明可由宿主检查的后置条件")
    if predicate.get("kind") == "measurement_valid":
        return session.sensing.check(
            camera=predicate.get("camera", "agentview"), color=predicate.get("color", "red")
        )
    elif predicate.get("kind") in ("visual_motion", "visual_grasp_estimate"):
        return session.sensing.visual_motion(
            predicate.get("from_event"),
            predicate.get("to_event"),
            predicate.get("min_translation", 0.03),
            predicate.get("relative_tolerance", 0.025),
            grasp=predicate["kind"] == "visual_grasp_estimate",
        )
    elif predicate.get("kind") in ("region_valid", "stereo_valid"):
        return session.sensing.region_check(predicate.get("measurement_event"))
    elif predicate.get("kind") == "visual_drop_estimate":
        return session.sensing.visual_drop(
            predicate.get("grasp_from_event"),
            predicate.get("grasp_to_event"),
            predicate.get("current_event"),
            predicate.get("relative_tolerance", 0.03),
        )
    elif predicate.get("kind") == "visible_relation":
        return session.sensing.visual_relation(
            predicate.get("object_event"),
            predicate.get("reference_event"),
            predicate.get("relation", "above_visible_surface"),
            predicate.get("tolerance", 0.02),
        )
    elif predicate.get("kind") == "trajectory_complete":
        return session.motion.check()
    else:
        return session.access.check(session.backend, predicate, session.meta["instruction"])
