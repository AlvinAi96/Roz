"""默认使用受限解释器。脚本只能以本段的临时令牌调用工具。"""

import json
import os
import sys
from pathlib import Path


def call(name, **arguments):
    from roz.runtime.client import Client

    client = Client(
        timeout=float(os.environ["ROZ_TOOL_TIMEOUT"]), segment_token=os.environ["ROZ_SEGMENT_TOKEN"]
    )
    return client.request(name, arguments)["result"]


def _diagnostic(error, source):
    """只提示程序中可修正的错误，不透传底层异常文本。"""
    from roz.runtime.restricted import RejectedProgram

    if isinstance(error, RejectedProgram):
        # 解释器生成的语法与预算提示，只涉及提交的程序。
        return str(error)
    if isinstance(error, KeyError) and error.args:
        key = error.args[0]
        if isinstance(key, str) and key.isidentifier() and len(key) <= 64 and key in source:
            return f"KeyError: {key!r}"
    if type(error) in (KeyError, IndexError, TypeError, ValueError, SyntaxError, ZeroDivisionError):
        return type(error).__name__
    return "Program failed. Check the arguments and last observation."


def main():
    source = Path(sys.argv[1]).read_text()
    namespace = {
        "__name__": "__roz_segment__",
        "observe": lambda camera=None: call("observe", camera=camera),
        "step": lambda action, repeat=1: call("step", action=action, repeat=repeat),
        "stop_action": lambda reason="program requested action stop": call(
            "stop_action", reason=reason
        ),
        "run_vla": lambda instruction, max_steps=15: call(
            "run_vla", instruction=instruction, max_steps=max_steps
        ),
        "execute_learned_policy": lambda policy_id, instruction, goal=None, gripper=-1.0, max_steps=50, tolerance=0.006: (
            call(
                "execute_learned_policy",
                policy_id=policy_id,
                instruction=instruction,
                goal=goal,
                gripper=gripper,
                max_steps=max_steps,
                tolerance=tolerance,
            )
        ),
        "check": lambda predicate: call("check", predicate=predicate),
        "capture": lambda camera="agentview", resolution=None: call(
            "capture",
            camera=camera,
            **({"resolution": resolution} if resolution is not None else {}),
        ),
        "basket_opening": lambda candidate_id: call("basket_opening", candidate_id=candidate_id),
        "propose_relative_placement": lambda reference_id, candidate_id, relation, second_reference_id=None: (
            call(
                "propose_relative_placement",
                reference_id=reference_id,
                candidate_id=candidate_id,
                relation=relation,
                second_reference_id=second_reference_id,
            )
        ),
        "placement_candidates": lambda reference_id, candidate_id, relation: call(
            "placement_candidates",
            reference_id=reference_id,
            candidate_id=candidate_id,
            relation=relation,
        ),
        "check_place": lambda first_id, after_id, reference_id, relation_kind="inside", target_id=None: (
            call(
                "check_place",
                first_id=first_id,
                after_id=after_id,
                reference_id=reference_id,
                relation_kind=relation_kind,
                target_id=target_id,
            )
        ),
        "check_grasp": lambda before_id, after_id, lifted_id=None, target_id=None: call(
            "check_grasp",
            before_id=before_id,
            after_id=after_id,
            lifted_id=lifted_id,
            target_id=target_id,
        ),
        "grasp_candidates": lambda candidate_id, geometry="auto": call(
            "grasp_candidates", candidate_id=candidate_id, geometry=geometry
        ),
        "prepare_grasp": lambda obs_id, target, pixel_xy=None: call(
            "prepare_grasp", obs_id=obs_id, target=target, pixel_xy=pixel_xy
        ),
        "measure": lambda obs_id, target: call("measure", obs_id=obs_id, target=target),
        "inspect_candidate": lambda candidate_id: call(
            "inspect_candidate", candidate_id=candidate_id
        ),
        "select_target": lambda candidate_id, instruction_fragment, basis, reference_ids=None: call(
            "select_target",
            candidate_id=candidate_id,
            instruction_fragment=instruction_fragment,
            basis=basis,
            reference_ids=reference_ids,
        ),
        "verify_target": lambda target_id, reference_id, candidate_id, phase: call(
            "verify_target",
            target_id=target_id,
            reference_id=reference_id,
            candidate_id=candidate_id,
            phase=phase,
        ),
        "measure_color": lambda capture_id, color="red": call(
            "measure_color", capture_id=capture_id, color=color
        ),
        "measure_region": lambda capture_id, bbox_xyxy, seed_xy=None: call(
            "measure_region", capture_id=capture_id, bbox_xyxy=bbox_xyxy, seed_xy=seed_xy
        ),
        "propose_contact_alignment": lambda part_event, support_event, phase="approach": call(
            "propose_contact_alignment",
            part_event=part_event,
            support_event=support_event,
            **({"phase": phase} if phase != "approach" else {}),
        ),
        "triangulate": lambda capture_id_a, pixel_xy_a, capture_id_b, pixel_xy_b: call(
            "triangulate",
            capture_id_a=capture_id_a,
            pixel_xy_a=pixel_xy_a,
            capture_id_b=capture_id_b,
            pixel_xy_b=pixel_xy_b,
        ),
        "solve_ik": lambda position, quaternion_wxyz=None: call(
            "solve_ik", position=position, quaternion_wxyz=quaternion_wxyz
        ),
        "propose_grasps": lambda capture_id=None, color="red", measurement_event=None: call(
            "propose_grasps",
            capture_id=capture_id,
            color=color,
            measurement_event=measurement_event,
        ),
        "check_collision": lambda joints=None, plan_id=None: call(
            "check_collision",
            joints=joints,
            **({"plan_id": plan_id} if plan_id is not None else {}),
        ),
        "gripper": lambda command, max_steps=16, opening_m=None: call(
            "gripper",
            command=command,
            max_steps=max_steps,
            **({"opening_m": opening_m} if opening_m is not None else {}),
        ),
        "execute": lambda plan_id, max_steps=300, gripper=0: call(
            "execute_joint_path", plan_id=plan_id, gripper=gripper, max_steps=max_steps
        ),
        "plan_motion": lambda target_pose, held_candidate_id=None, preview_grasp=None, straight=False, contact_measurement_event=None: (
            call(
                "plan_motion",
                target_pose=target_pose,
                held_candidate_id=held_candidate_id,
                preview_grasp=preview_grasp,
                straight=straight,
                contact_measurement_event=contact_measurement_event,
            )
        ),
        "plan_joint_path": lambda joints: call("plan_joint_path", joints=joints),
        "plan_candidates": lambda candidates: call("plan_candidates", candidates=candidates),
        "grasp_visible": lambda target_id, candidate_id, max_steps=600: call(
            "grasp_visible", target_id=target_id, candidate_id=candidate_id, max_steps=max_steps
        ),
        "place_visible": lambda target_id, held_candidate_id, destination_id, relation, max_steps=500, withdraw_after_release=True, second_reference_id=None: (
            call(
                "place_visible",
                second_reference_id=second_reference_id,
                target_id=target_id,
                held_candidate_id=held_candidate_id,
                destination_id=destination_id,
                relation=relation,
                max_steps=max_steps,
                withdraw_after_release=withdraw_after_release,
            )
        ),
        "transfer_visible": lambda target_id, candidate_id, destination_id, relation, max_steps=1000, withdraw_after_release=True: (
            call(
                "transfer_visible",
                target_id=target_id,
                candidate_id=candidate_id,
                destination_id=destination_id,
                relation=relation,
                max_steps=max_steps,
                withdraw_after_release=withdraw_after_release,
            )
        ),
        "adjust_view": lambda target_pose, camera, held_candidate_id=None, max_steps=70: call(
            "adjust_view",
            target_pose=target_pose,
            camera=camera,
            held_candidate_id=held_candidate_id,
            max_steps=max_steps,
        ),
        "translate_visible": lambda contact_measurement_event, displacement_world, max_steps=300: (
            call(
                "translate_visible",
                contact_measurement_event=contact_measurement_event,
                displacement_world=displacement_world,
                max_steps=max_steps,
            )
        ),
        "execute_joint_path": lambda plan_id, gripper=-1.0, max_steps=300: call(
            "execute_joint_path", plan_id=plan_id, gripper=gripper, max_steps=max_steps
        ),
        "go_home": lambda max_steps=None: call("go_home", max_steps=max_steps),
        "task_context": lambda: call("task_context"),
        "search_experience": lambda query, context=None, limit=5: call(
            "search_experience", query=query, context=context, limit=limit
        ),
        "save_experience": lambda summary, conditions, evidence_events, approach="", possible_cause="", caveats="", scope="backend": (
            call(
                "save_experience",
                summary=summary,
                conditions=conditions,
                evidence_events=evidence_events,
                approach=approach,
                possible_cause=possible_cause,
                caveats=caveats,
                scope=scope,
            )
        ),
        "record_model_call": lambda **kwargs: call("record_model_call", **kwargs),
        "remember": lambda key, value, evidence_event: call(
            "remember", key=key, value=value, evidence_event=evidence_event
        ),
    }
    if os.environ.get("ROZ_RESTRICTED") == "1":
        from roz.runtime.restricted import Interpreter, enforce_worker_limits

        enforce_worker_limits()

        allowed = set(os.environ["ROZ_PROGRAM_TOOLS"].split(","))
        aliases = {"execute": "execute_joint_path"}
        tools = {
            k: v
            for k, v in namespace.items()
            if aliases.get(k, k) in allowed and k != "record_model_call"
        }
        try:
            result = Interpreter(tools).run(source)
            output = json.dumps({"result": result}, ensure_ascii=False, allow_nan=False)
        except Exception as error:
            Path("stderr.txt").write_text(_diagnostic(error, source) + "\n")
            raise
        Path("stdout.txt").write_text(output + "\n")
        return
    exec(compile(source, sys.argv[1], "exec"), namespace)
    print(json.dumps({"result": namespace.get("result")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
