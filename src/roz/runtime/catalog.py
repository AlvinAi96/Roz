"""按授权条件公开可用工具及其证据边界。"""

CATALOG = [
    dict(name="propose_contact_alignment", category="perception_measurement",
         description="用同帧可见细长部件与相邻平面的选区生成候选夹爪朝向和外法向"),
    dict(name="select_target", category="perception_measurement",
         description="以当前候选、指令原句片段和可见依据记录待核对的目标实体"),
    dict(name="verify_target", category="state_result_check",
         description="按抓取前、抬升后、持物、松爪后阶段核对本轮同一实体的可见证据"),
    dict(
        name="basket_opening",
        category="perception_measurement",
        description="测量矩形容器口沿的中心、方向和开口大小",
    ),
    dict(
        name="check_place",
        category="perception_measurement",
        description="核对松爪后物体稳定性、位于支撑面上或进入测得的容器开口",
    ),
    dict(name="propose_relative_placement", category="planning",
         description="同帧主视图测量相对方向、可见足迹与支撑面，返回有序放置候选"),
    dict(name="placement_candidates", category="planning",
         description="按物体可见足迹及实测支撑面或容器开口，寻找有余量的放置参考点"),
    dict(
        name="check_grasp",
        category="perception_measurement",
        description="比较闭合后和抬升后的观测，区分随动、空抓、掉落与证据不足",
    ),
    dict(
        name="gripper",
        category="control",
        description="关节保持时开合夹爪，或用 preset 和 opening_m 预设中间开度，返回实测值和动作计数",
    ),
    dict(
        name="plan_motion",
        category="planning",
        description="位姿声明 frame=base 或 frame=world。straight=true 时保持朝向，采样检查定向直线平移",
    ),
    {
        "name": "grasp_candidates",
        "category": "planning",
        "description": "按可见截面及夹爪标定返回基座系抓取和接近位姿，支持一般表面和直立圆柱",
    },
    {
        "name": "measure",
        "category": "perception_measurement",
        "description": "按描述分割当前帧，返回二维候选与可用的基座系点云",
    },
    {
        "name": "inspect_candidate",
        "category": "perception_measurement",
        "description": "裁出当前候选的原始 RGB 像素并标明来源，供区分相似物体",
    },
    {
        "name": "measure_region",
        "category": "perception_measurement",
        "description": "Image-selected pixel ROI / seeded RGB-depth region, partial visible cloud and explicit quality; no semantic asset mapping",
    },
    {
        "name": "execute_learned_policy",
        "category": "learned_policy",
        "description": "Bounded goal-conditioned learned controller from a registered checksummed artifact; instruction scope and training domain are explicit",
    },
    {
        "name": "stop_action",
        "category": "execution_control",
        "description": "Request cooperative stop and revoke queued program requests; cannot preempt a hung native step",
    },
    {
        "name": "observe",
        "category": "perception_measurement",
        "description": "Current measurement with provenance, frame, calibration and budget",
    },
    {
        "name": "step",
        "category": "execution_control",
        "description": "Bounded native control action; actual state and debit returned",
    },
    {
        "name": "check",
        "category": "state_result_check",
        "description": "Host-owned PASS/FAIL/UNKNOWN predicate evidence",
    },
    {
        "name": "remember",
        "category": "task_memory",
        "description": "Associate a fact with an execution evidence event",
    },
    {
        "name": "capture",
        "category": "perception_measurement",
        "description": "Acquire calibrated RGB-D from agentview or eye-in-hand; artifact and scene revision returned",
    },
    {
        "name": "measure_color",
        "category": "perception_measurement",
        "description": "Connected color mask, world surface cloud and quality gates from a current RGB-D capture",
    },
    {
        "name": "solve_ik",
        "category": "manipulation_motion_planning",
        "description": "6D numerical IK with joint limits and native endpoint contact checks",
    },
    {
        "name": "propose_grasps",
        "category": "manipulation_motion_planning",
        "description": "Unverified top-pinch candidates from current RGB-D surface and explicit Panda/box priors",
    },
    {
        "name": "check_collision",
        "category": "manipulation_motion_planning",
        "description": "Native enabled penetrating contacts at a joint configuration",
    },
    {
        "name": "plan_joint_path",
        "category": "manipulation_motion_planning",
        "description": "Sampled direct or RRT-Connect joint path tied to current scene revision",
    },
    {
        "name": "execute_joint_path",
        "category": "execution_control",
        "description": "Joint-controller feedback tracking with local collision rechecks and actual step accounting",
    },
    {
        "name": "prepare_grasp",
        "category": "manipulation_motion_planning",
        "description": "同帧目标测量和接近逆解，供本轮视觉抓取复用",
    },
    {
        "name": "plan_candidates",
        "category": "manipulation_motion_planning",
        "description": "按首选顺序试算至多六个位姿，同一帧复用障碍几何，选首条通过的轨迹",
    },
    {
        "name": "grasp_visible",
        "category": "execution_control",
        "description": "仅在受限程序中，对已选目标接近、夹取、试抬和核对身份",
    },
    {
        "name": "place_visible",
        "category": "execution_control",
        "description": "仅在受限程序中，支持可见支撑面、容器和视觉模式下的相对放置，动作后看图判断",
    },
    {
        "name": "transfer_visible",
        "category": "execution_control",
        "description": "仅在受限程序中完成一件已选物体的抓放，保持独立抓取和放置复核",
    },
    {
        "name": "adjust_view",
        "category": "execution_control",
        "description": "仅在受限程序中，短平移或微转腕并补拍。持物需提供核对过的候选",
    },
    {
        "name": "translate_visible",
        "category": "execution_control",
        "description": "仅在受限程序中，按世界系位移分段拉动已夹住的可见部件，逐段验证随动",
    },
    {
        "name": "go_home",
        "category": "execution_control",
        "description": "Plan and verify empty-gripper return to initial joints; may use protected reserve",
    },
    {
        "name": "task_context",
        "category": "task_memory",
        "description": "Compact plan, recent outcomes, observation validity, failure history and reused experience references",
    },
    {
        "name": "search_experience",
        "category": "experience_memory",
        "description": "Condition-filtered lexical retrieval with detached evidence checks; evaluation uses frozen snapshot",
    },
    {
        "name": "save_experience",
        "category": "experience_memory",
        "description": "Development-only promotion of an interpreted lesson backed by selected host outcome events",
    },
    {
        "name": "record_model_call",
        "category": "accounting",
        "description": "Record externally reported visible model I/O, terminal error/response and optional usage/cost; unknown remains unknown",
    },
]


def tool_catalog(access):
    """Describe the selected information condition, not legacy oracle semantics."""
    result = []
    descriptions = {
        "capture": "Declared RGB or RGB-D camera; optional native256/512 resolution if supported; calibration and capture-linked proprioception, no hidden scene labels",
        "solve_ik": "Standalone robot CAD FK/IK, joint limits and robot self-contact only",
        "propose_grasps": "Unverified candidates from selected visible surfaces and declared gripper geometry",
        "check_collision": "Whole moving robot CAD vs current observed occupied cells, plus TCP free-ray samples; unseen space and hidden payload UNKNOWN",
        "plan_joint_path": "Sampled joint path in an observed collision model; stale captures rejected, hidden geometry UNKNOWN",
    }
    for tool in CATALOG:
        if tool["name"] in ("search_experience", "save_experience") and not access.get(
            "task_prior"
        ):
            continue
        if tool["name"] == "record_model_call" and not access.get("trusted_code"):
            continue
        if tool["name"] in {"translate_visible", "adjust_view", "propose_relative_placement"} and (access.get("privileged") or access.get("sensors") != "rgbd"):
            continue
        item = dict(tool)
        if not access.get("privileged") and item["name"] in descriptions:
            item["description"] = descriptions[item["name"]]
        result.append(item)
    result.append(
        {
            "name": "triangulate",
            "category": "perception_measurement",
            "description": "Two agent-selected matching RGB pixels plus declared calibration; no rendered depth; baseline/reprojection/staleness gates",
        }
    )
    return result
