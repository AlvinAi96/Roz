"""工具名白名单。调用者只能选择登记的入口，不能访问任意宿主属性。"""


class InvalidArguments(RuntimeError):
    """参数不符合工具契约，详细异常只写入私有诊断。"""


def dispatch(session, name, arguments):
    """按会话权限选择规划器，传感器模式禁止访问仿真场景碰撞信息。"""
    from roz.benchmarks.libero_pro.adapter import PROFILE
    from roz.benchmarks.libero_pro.checks.coverage import coverage

    PROFILE.require(name)
    if event := coverage(session.visual_execution, name):
        return {"status": event.rule.code, "reason": event.rule.hint, "incident": event.public()}
    if name == "record_model_call" and not session.access.trusted_code:
        raise ValueError("model accounting is a host-only operation for restricted policies")
    from functools import partial

    from roz.tools.perception.common.basket import basket_opening
    from roz.tools.perception.common.candidate_image import inspect_candidate
    from roz.tools.action.single.closed_grasp import grasp_visible
    from roz.tools.planning.common.relative_placement import propose_relative_placement
    from roz.tools.planning.single.prepare import prepare_grasp
    from roz.tools.action.single.closed_place import place_visible
    from roz.tools.action.single.closed_transfer import transfer_visible
    from roz.tools.perception.common.contact_alignment import propose_contact_alignment
    from roz.tools.action.single.contact_translation import translate_visible
    from roz.tools.planning.single.cylinder import grasp_candidates
    from roz.tools.verification.common.grasp_check import check_grasp
    from roz.tools.action.single.gripper import gripper
    from roz.tools.verification.common.place_check import check_place
    from roz.tools.planning.common.placement_geometry import placement_candidates
    from roz.tools.perception.common.target_identity import select_target, verify_target
    from roz.tools.action.single.view_adjustment import adjust_view
    from roz.tools.action.single.vla import run_vla

    planner = session.motion if session.access.privileged else session.sensor_motion
    methods = {
        "observe": session.observe,
        "step": session.step,
        "stop_action": session.request_cancel,
        "run_vla": partial(run_vla, session),
        "execute_learned_policy": session.learning.run,
        "check": session.check,
        "capture": session.sensing.capture,
        "propose_relative_placement": partial(propose_relative_placement, session),
        "prepare_grasp": partial(prepare_grasp, session),
        "grasp_candidates": partial(grasp_candidates, session),
        "measure": session.measurements.measure,
        "inspect_candidate": partial(inspect_candidate, session),
        "select_target": partial(select_target, session),
        "verify_target": partial(verify_target, session),
        "measure_color": session.sensing.measure,
        "measure_region": session.sensing.measure_region,
        "propose_contact_alignment": partial(propose_contact_alignment, session),
        "triangulate": session.sensing.triangulate,
        "solve_ik": session.motion.ik,
        "propose_grasps": session.motion.grasps,
        "check_collision": planner.collision,
        "basket_opening": partial(basket_opening, session),
        "check_place": partial(check_place, session),
        "placement_candidates": partial(placement_candidates, session),
        "check_grasp": partial(check_grasp, session),
        "gripper": partial(gripper, session),
        "plan_motion": session.sensor_motion.plan_motion,
        "plan_candidates": session.sensor_motion.plan_candidates,
        "grasp_visible": partial(grasp_visible, session),
        "place_visible": partial(place_visible, session),
        "transfer_visible": partial(transfer_visible, session),
        "adjust_view": partial(adjust_view, session),
        "translate_visible": partial(translate_visible, session),
        "plan_joint_path": planner.plan,
        "execute_joint_path": planner.execute,
        "go_home": planner.home,
        "task_context": session.context,
        "search_experience": session.experiences.search,
        "save_experience": session.experiences.save,
        "record_model_call": session.accounting.record,
        "remember": session.remember,
    }
    if name not in methods:
        raise ValueError(f"unknown tool {name}")
    return methods[name](**arguments)
