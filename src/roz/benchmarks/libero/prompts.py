"""只给出已授权操作的参数。外层协议和程序入口均由 Operations 声明。"""

FIELDS = {
    "observe": "",
    "measure": "obs_id, target",
    "capture": 'camera="agentview" 或 "robot0_eye_in_hand", resolution=null 或 256 或 512',
    "measure_region": "capture_id, bbox_xyxy, seed_xy=null",
    "measure_color": "capture_id, color",
    "triangulate": "capture_id_a, pixel_xy_a, capture_id_b, pixel_xy_b",
    "inspect_candidate": "candidate_id",
    "select_target": "candidate_id, instruction_fragment, basis, reference_ids=null",
    "verify_target": "target_id, reference_id, candidate_id, phase",
    "basket_opening": "candidate_id",
    "propose_contact_alignment": 'part_event, support_event, phase="approach"',
    "solve_ik": "position, quaternion_wxyz=null",
    "plan_motion": "target_pose, held_candidate_id=null, preview_grasp=null, straight=false, contact_measurement_event=null",
    "plan_joint_path": "joints",
    "plan_candidates": "candidates=[{target_pose,held_candidate_id,preview_grasp},...]",
    "prepare_grasp": "必填 obs_id 和 target，pixel_xy=null",
    "grasp_candidates": 'candidate_id, geometry="auto"（可选 "cylinder" 或 "surface"）',
    "propose_grasps": "capture_id=null, color, measurement_event=null",
    "placement_candidates": 'reference_id, candidate_id, relation="on" 或 "inside"',
    "propose_relative_placement": "reference_id, candidate_id, relation, second_reference_id=null",
    "check": "predicate",
    "check_grasp": "before_id, after_id, lifted_id=null, target_id=null",
    "check_place": 'first_id, after_id, reference_id, relation_kind="inside", target_id=null',
    "check_collision": "joints=null 或 plan_id",
    "step": "action, repeat=1",
    "gripper": 'command="open" 或 "close" 不传开度，仅 "preset" 必填 opening_m（米），max_steps=16',
    "execute_joint_path": "plan_id, max_steps=300, gripper=-1（1 保持闭合）",
    "grasp_visible": "target_id, candidate_id, max_steps=600",
    "place_visible": "target_id, held_candidate_id, destination_id, relation, max_steps=500, withdraw_after_release=true, second_reference_id=null",
    "transfer_visible": "target_id, candidate_id, destination_id, relation, max_steps=1000",
    "adjust_view": "target_pose, camera, held_candidate_id=null, max_steps=70",
    "translate_visible": "contact_measurement_event, displacement_world, max_steps=300",
    "go_home": "max_steps=null",
    "task_context": "",
    "remember": "key, value, evidence_event",
    "stop_action": "reason",
    "run_vla": "instruction, max_steps=15",
    "execute_learned_policy": "policy_id, instruction, goal, gripper, max_steps, tolerance",
    "search_experience": "query, context=null, limit=5",
    "save_experience": 'summary, conditions, evidence_events, approach="", possible_cause="", caveats="", scope="backend"',
}


def guide(enabled):
    lines = [
        "每个操作是扁平字典，op 为名称，其余键是参数。仅使用 robot。封存后说明依据与不确定性。",
        "观察回执的 obs_id 或动作回执的 after.obs_id 对应附图，末端在 observation.eef。像素以原图左上角为原点。",
        "位姿需要 frame（base 或 world）、position（米）、quaternion_wxyz。末端在世界系，点云在基座系。",
        "动作上限用 max_steps，实际步数按回执扣减。程序中只收到公开数值，需看图时返回。",
    ]
    if "measure" in enabled:
        lines.append(
            '例如 {"op":"measure","obs_id":"换成当前编号","target":"可见物体描述"}。批量调用按顺序返回。'
        )
    if "propose_relative_placement" in enabled:
        lines.append(
            "相对位置用 right_of、left_of、in_front_of、behind、next_to 或 between，"
            "只有 between 传第二参照。"
        )
    if {"measure", "prepare_grasp", "select_target", "grasp_visible", "place_visible"} <= enabled:
        lines.extend(
            (
                "清晰抓放可在同一帧合并 prepare_grasp 和目的地 measure。用原图像素消歧，按画面给出 select_target 的依据。",
                "使用准备好的接近轨迹试抬。拿稳后凭新图测量持物，把当前持物编号和目的地编号交给放置操作。",
                "移动回执的 PASS 只表示动作完成。以松手后的新图复核。停止时先看已执行步数和原因，避免重复动作。",
            )
        )
    lines.append("以下列出各 op 的参数名和默认值，按字典传参。")
    lines.extend(f"{name}: {args or '无参数'}" for name, args in FIELDS.items() if name in enabled)
    return "\n".join(lines)
