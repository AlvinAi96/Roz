"""仿真进程只接收一次已命名的操作。源码、解释器和模型连接留在策略端。"""

from roz.runtime.checkpoint.record import receive
from .checks.coverage import coverage
from .queries import suggest_recapture


def invoke(runtime, name, arguments, *, start_program=False):
    allowed = runtime.adapter.session_tools(
        runtime.access.json(), vla=runtime.vla_socket, learned=runtime.learning.models
    )
    if (
        not isinstance(name, str)
        or name not in allowed
        or not isinstance(arguments, dict)
        or type(start_program) is not bool
        or runtime.access.trusted_code
    ):
        raise ValueError("未授权的操作")
    moving = name in runtime.adapter.ACTIONS
    with runtime.tool_lock:
        runtime.guard()
        if moving and runtime.meta["failure_checkpoints"]:
            from .checkpoint import capture

            receive(runtime.records.root, lambda: capture(runtime))
        if start_program:
            runtime.usage.start_program()
        if not moving:
            result = runtime.tool(name, arguments)
            if name in {"measure", "prepare_grasp"} and "capture" in allowed:
                return suggest_recapture(runtime, name, result)
            return result

        # 操作作用域由宿主建立和撤销，不能通过模型参数指定。每一控制步仍由 _step 扣费。
        before = runtime.actions
        runtime.motion.last_execution = None
        runtime.measurements.outcomes.clear()
        runtime.active = name
        runtime.visual_execution = not runtime.access.privileged
        try:
            result = runtime.tool(name, arguments)
            packet = runtime.observe()
            return {**result, "actual_steps": runtime.actions - before, "after": packet}
        finally:
            runtime.active = None
            runtime.visual_execution = False
            runtime.persist()


def dispatch(session, name, arguments):
    """按会话权限选择规划器，传感器模式禁止访问仿真场景碰撞信息。"""
    session.adapter.PROFILE.require(name)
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
