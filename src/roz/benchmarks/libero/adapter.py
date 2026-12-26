from .checks.coverage import RULE, DIAGNOSTICS, coverage
from roz.benchmarks import load
from roz.runtime.policy import declaration, validate_mode
from roz.runtime.segments.catalog import CATALOG

SUPPORTED = {item["name"] for item in CATALOG} | {"run_vla"}
PROFILE = load(
    __file__,
    arms=("panda",),
    capabilities=("joint_control",),
    supported=SUPPORTED,
    private=(RULE,),
    sources=("steps", "remaining", "reserve", "visual_execution"),
    diagnostics=DIAGNOSTICS,
)
BASE = """你是仿真任务中的在线编程策略。只可调用 robot 工具。其他内置工具一律不可使用，
包括命令行、文件、网页、图像工具、资源查询、时钟、补丁、目标管理和子代理。
仅使用本次任务的指令、当前传感器、通用机器人硬件标定和当前回合反馈。
按本次声明独立规划和修订操作，禁止虚构结果。根据观测证据和预算决定何时封存，说明未解决的不确定性。"""
SESSION = """使用 robot(command, payload)。
运行中直接提交工具请求。计划填在 plan，中间回执由宿主记录。
封存后只输出一行 JSON，包含 status 和 evidence_event。没有证据编号时填 null。若有未解决的问题，另加一条简短的 reason。
observe 和 context 传 {}。observe 返回 observation、frame 和 budget，末端位置在 observation.eef。
plan 传 {"stages":[{"id":字符串,"title":简短标题,"goal":完整目标},...]}。title 供回放展示。
按可独立验收的目标拆阶段。若是一个已选物体、一个已选目的地、同一抓放关系且场景清楚，
提交一个搬放阶段；夹爪准备、下探、抬升和松爪通常作为本阶段内的程序步骤。
多个物体、需要先打开的遮挡、不同控制方式或重要中间状态，按实际依赖分段。
新观测显示目标歧义、先决条件改变或失败需接管时，可修订计划。"""
QUERY = """tool 传 {"name":工具名,"arguments":参数对象}。
同一场景下已能确定参数的多项查询，用 batch 传 {"calls":[{"name":工具名,"arguments":参数对象},...]}，
一次最多 6 项，按输入顺序逐项返回。用于一次比较同帧的多个选区、物体或候选位姿，减少模型往返；
查询间不能引用同批才返回的编号。失败项单独返回。动作、目标核对、记忆和程序命令仍用单独入口。"""
SEGMENT = """execute 传 {"segment":{"id":阶段编号,"code":Python源码,"estimated_actions":预计步数,
"timeout_s":超时秒数,"preconditions":[检查条件,...],"postconditions":[检查条件,...]}}。
在线非特权执行的两个条件列表可省略。将程序返回值赋给 result。"""
SINGLE = """execute 仅接受单个操作，不可提交代码。
传 {"segment":{"id":阶段编号,"estimated_actions":预计步数,"operation":{"name":工具名,"arguments":参数对象}}}。"""
FEEDBACK = """执行回执附动作后的当前画面。先看画面，再决定是否单独调用检查。
same_as 引用同一回执中的重复值。actual 可指向 observation.observation，标定可指向同帧的 calibration。
checkpoint 传 {}，restore 传 {"checkpoint":编号,"reflection":失败反思}。
finish 传 {}，不可撤销。初始 context 已提供，只在分支或预算需更新时重新查询。"""
SIGNATURES = """可用工具及参数如下。
observe(), measure(obs_id,target), inspect_candidate(candidate_id), grasp_candidates(candidate_id,geometry="auto"), check_grasp(before_id,after_id,lifted_id=null,target_id=null),
select_target(candidate_id,instruction_fragment,basis,reference_ids=null), verify_target(target_id,reference_id,candidate_id,phase),
propose_relative_placement(reference_id,candidate_id,relation,second_reference_id=null),
placement_candidates(reference_id,candidate_id,relation="on" 或 "inside"),
check_place(first_id,after_id,reference_id,relation_kind="inside",target_id=null),
basket_opening(candidate_id), task_context(), capture(camera="agentview"
or "robot0_eye_in_hand",resolution=null or 256 or 512), measure_region(capture_id,bbox_xyxy=[x0,y0,x1,y1],seed_xy=[x,y]
or null), triangulate(capture_id_a,pixel_xy_a,capture_id_b,pixel_xy_b), measure_color(capture_id,color="red"/"green"/"blue"), solve_ik(position,
quaternion_wxyz=null), propose_grasps(capture_id=null,color="red",measurement_event=null), check_collision(joints=null 或 plan_id=轨迹编号),
plan_motion(target_pose,held_candidate_id=null,preview_grasp=null,straight=false,contact_measurement_event=null), plan_joint_path(joints),
execute_joint_path(plan_id,max_steps=300,gripper=0) 跟踪计划，gripper=1 维持闭夹爪指令。
plan_candidates(candidates=[{"target_pose":pose,"held_candidate_id":编号或null,"preview_grasp":位姿或null},...]),
go_home(max_steps=null), check(predicate), remember(key,value,evidence_event),
stop_action(reason), gripper(command,max_steps=16,opening_m=null), prepare_grasp(obs_id,target,pixel_xy=null),
grasp_visible(target_id,candidate_id,max_steps=600), place_visible(target_id,held_candidate_id,destination_id,relation,max_steps=500),
transfer_visible(target_id,candidate_id,destination_id,relation,max_steps=1000).
位姿必填 frame、position 和 quaternion_wxyz。observe 的 eef 是世界坐标，measure 与 grasp_candidates 使用基座坐标。"""
GUIDE = """observe、capture 与 inspect_candidate 附带图像。像素坐标以原图左上角为原点。
运动学规划核对关节限位和逆解。根据相机画面判断是否需要碰撞诊断。
对遮挡或狭窄区域，可在程序外用 tool 调用 check_collision，提供关节位姿或已有轨迹编号。
同一画面沿用已有的测量编号。比较位姿时优先用一次 plan_candidates，提交按视觉优先级排好的不同候选。
阅读 task_context 中的工具适用条件。plan_motion 位姿写成 {"frame":"base" 或 "world",
"position":[x,y,z],"quaternion_wxyz":[w,x,y,z]}，位置单位为米。observe 的 eef 是世界坐标；
measure 得到的点云和 grasp_candidates 的位姿用基座坐标。已生成的抓取位姿原样传入。
接近细长突出部时，可在同一帧分别测量部件与相邻平面，用
propose_contact_alignment(part_event,support_event) 取得可见几何支持的接近位姿与面外法向。
可用 plan_candidates 筛选可到达的接近位姿。遇到停滞或视野不足时，先读回执和当前画面。
先到接近位，再用看得清局部的当前图像重选部件与相邻面。phase="engage" 会返回当前腕部附近的夹持入位候选和半开开度建议。
在空爪接近位调用 gripper("preset", max_steps=42, opening_m=建议开度)。开度到位后重新取证，用同一程序比较 contact_pose 并以 gripper=0 保持开度入位。入位通过才闭爪。
闭爪后同时核对开度和图像。开度若明显大于候选的 visible_jaw_span_m，先确认夹指接触了哪处表面。
用当前 RGB-D 选区测量夹指间的可见接触表面。夹稳且从观测得到运动方向和剩余距离时，
优先在一个受限程序内用 translate_visible(contact_measurement_event, displacement_world, max_steps=300) 提交整段位移。
位移是世界系三维向量，单位为米，整段长 0.01 至 0.25 米。工具会自行分成至多 0.05 米的短段，完成后根据回执画面核对位移。
单独使用 plan_motion(straight=True, contact_measurement_event=...) 时，单条路径上限为 0.06 米。方向或距离不明时先取证。
中止后核对实际末端和新观测，再决定是否继续剩余位移。
同一受限程序可串起计划和执行，动作后用回执画面判断下一步。
取景微调用 adjust_view(target_pose,camera,held_candidate_id=null,max_steps=70)，单次最多 60 毫米和 12 度。
微调返回实际动作和当前图编号。先判断本段目标是否取得所需证据，再决定续接。遇到碰撞、滑脱或证据不足时停止，引用本次回执。
将当前有效选区的 evidence_event 传给 propose_grasps 的 measurement_event，或提供 capture_id 与颜色。
逆解核对末端误差和关节限位。按需碰撞诊断使用当前 RGB-D，遮挡和持物隐藏几何仍然未知。
规划回执提供 plan_id、采样点数、关节端点和诊断。执行时使用 plan_id，宿主记录保存完整关节路径。
自定义程序需要逐航点诊断时，规划查询的 arguments 可以加 include_waypoints=true。
程序内可以使用上列函数和 step(action,repeat=1)，移动和策略执行只能在程序内调用。
包装相近或类别有歧义时，先用 measure 以中性类别词找齐同类物体，不要把猜测的颜色、品牌、位置写进分割提示。
在 select_target 前用 robot(command="compare_candidates",payload={"candidate_ids":[候选编号,...]}) 同时查看同一帧的 2 至 6 个不同候选原图局部。
按 inline_image_index 对应附图，结合全景比较可见文字、图案和形状，不能凭检测分数选定。缺图或看不清时换词、补拍或 inspect_candidate，
对每张候选图先独立判断最可能的商品和可能混淆的另一类别。逐一核对局部字母、图案描绘的具体内容及反证，不能只看配色、远近或遮挡程度。
若文字不清且有竞争解释，在移动物品前优先用另一相机或视角复核，特别注意部分遮挡物露出的文字线索。在 basis 里写出排除其他候选的具体证据。
不要臆测标签。用 select_target 的 basis 说明对比依据和仍有的疑点。清晰唯一的目标可直接选择。
抓持把握高且无中途判断需求时可调用 transfer_visible(target_id,candidate_id,destination_id,
relation="on" 或 "inside",max_steps=1000)，根据回执画面判断是否已放好。
组合程序包含多段跟踪，提交时按剩余时间给足 timeout_s，可用 420 秒作为起点。
软件在抓取时准备目的地。最后一次放置可传 withdraw_after_release=False，松爪后看原地图，再决定封存。复杂抓放可分别调用
grasp_visible(target_id,candidate_id,max_steps=600)
和 place_visible(target_id,held_candidate_id,destination_id,relation,max_steps=500)。
视觉抓放优先用以下短流程。只使用本次运行的证据和编号，直接发下一条工具请求。
1. 开爪停稳后看图，精细操作用 capture(resolution=512)。按此图选定目标像素。
2. 同一次 batch 用 prepare_grasp(obs_id,target,pixel_xy=[x,y]) 和 measure(obs_id,target=目的地短语)。
前者用原图像素在目标分割框中消歧并返回 candidate_id 和首选接近轨迹，只有一个目标可省 pixel_xy。
3. 按图 select_target 后，直接在程序中 result=grasp_visible(target_id,candidate_id)。它复用该轨迹。
4. 看试抬图决定是否搬运。抓取动作 PASS 只代表运动完成。已抓住时，用回执 observation.obs_id
直接 measure 取得当前持物候选，结合原目的地编号调用 place_visible，松爪后看图决定封存。
相对放置时，按主视图同一新帧同时测量持物和参照物。分割短语无匹配时优先按画面换成形状、颜色或外观类别短语进行 batch 测量。
调用 propose_relative_placement(参照编号,持物编号,关系)
取得按优先级排列的候选中心（基座米）。从当前图选择后，程序内优先直接调用
place_visible(目标编号,持物编号,参照编号,关系)，工具会在高处转向，使开合轴沿参照边切线，补偿旋转后的持物偏移，再下探、松爪和上撤。
落点可见且条件允许时优先直接用该组合程序，估算最多 700 步，可传 max_steps=700。候选是物体中心，不能直接当作末端坐标。
关系可用 right_of、left_of、in_front_of、behind、next_to 或 between，between 两处都加 second_reference_id。
相对关系不使用 transfer_visible。若当前已持物，先看图确认后直接从放置开始，无需重新抓取。
遮挡或多目标时按图选取，必要时补拍。可行轨迹无需反复比选，已完成的动作不重复。
同一分支的多个物体放入同一容器时，后续程序沿用已核对的 destination_id。宿主用新图确认参考面；画面变化时重新测量。
如果初始为空爪而开度不足，用准备段 gripper("open")，保持关节停稳后再取图选择候选。
可声明 {"kind":"eef_at","position":准备段实际末端坐标,"tolerance":0.03} 检查期间未偏离。
抓取用当前候选和全开夹爪。动作后用新画面确认持物并选定当前候选，再把它和目的地候选交给放置。
已有明确位姿时也可直接用 plan_motion、execute 和 gripper 完成动作。
闭环停止时返回 step、reason、actual_steps 和 evidence，先核对实际夹爪状态再决定继续。
已执行过的程序从实际停止位置续接。目标未变时沿用原阶段编号，优先用同一程序完成微调、补拍和复核。
result 优先保留 status、停止环节、实际步数及后续所需的候选或证据编号。短恢复成功时继续本阶段，不额外提交计划。
碰撞或净空已导致一次规划耗尽时，先根据回执改变视角、起点或路径方向，再提交下一次规划。
输入遵循 observation 中的 action_dim、action_bounds 和 control_spec。最后一维控制夹爪。
普通函数和列表推导可用，不能使用 .get 等属性。数学和集合函数包括
abs/min/max/sum/len/float/int/bool/round/sorted/all/any/sqrt/sin/cos/atan2/acos/asin/tan/exp/log/isfinite 和 pi。
程序之间只通过当前会话的证据保留信息。step 返回值中也有 observation。
条件格式如下，距离单位为米。
普通移动的 eef_at 省略 tolerance 时用 0.02。优先只在画面仍有疑问时调用相关诊断。
接触后的子任务优先核对物体状态，勿以末端坐标当作结果。需要验证部件相对于固定参照的
位移时，可从动作前后已有画面各测量两个局部区域，用 tool 单独调用 check
{"kind":"visual_relative_motion","object_before":事件号,"reference_before":事件号,
"object_after":事件号,"reference_after":事件号,"min_translation":可见位移目标（米）}，
使用相同相机，遮挡时按需补拍。不要对每一步重复取图和测量。
{"kind":"eef_at","position":[x,y,z],"tolerance":metres};
{"kind":"region_valid" or "stereo_valid","measurement_event":measurement_event};
{"kind":"measurement_valid","camera":camera,"color":color};
{"kind":"trajectory_complete"}; {"kind":"grasp_check"}; {"kind":"place_check"}; {"kind":"visual_motion" or "visual_grasp_estimate",
"from_event":earlier_ROI_event,"to_event":current_ROI_event,"min_translation":metres,
"relative_tolerance":metres}.
视觉估计依据两次可见表面与夹爪运动，无法证明物体身份或实际接触。运行中 grasped 和 task_success 返回 UNKNOWN。
抓放任务先用 select_target 记录可见的语义依据。有身份歧义时可调用 verify_target，
reference_id 来自上一轮已通过的候选。报告实际画面是否支持抓持和放置。
条件可声明 {"kind":"target_identity","target_id":目标编号,"phase":核对阶段}。
其他可见关系条件如下。
{"kind":"visual_drop_estimate","grasp_from_event":id,"grasp_to_event":id,"current_event":id};
{"kind":"visible_relation","object_event":id,"reference_event":id,
"relation":"above_visible_surface" or "near_visible_surface" or "within_visible_aabb",
"tolerance":metres}.
受限程序内可用 execute(plan_id,max_steps=300) 跟踪关节轨迹并保持当前夹爪指令，gripper("open" 或 "close",max_steps=16) 单独开合。
可见范围不足以确认完整包含。execute_joint_path、go_home 仅限在已批准的程序内调用。
"""


def protocol(selected):
    """声明和示例随模式一起切换，避免单步模式收到程序示例。"""
    validate_mode(selected)
    parts = [SESSION]
    if selected != "code_only":
        parts.append(QUERY)
    else:
        parts.append("在受限程序内完成所有查询与动作。独立查询也写进 segment.code。")
    parts.extend([SINGLE if selected == "tool_only" else SEGMENT, FEEDBACK])
    return "\n".join(parts)


SDK = "\n".join((protocol("hybrid"), SIGNATURES, GUIDE))


def model_tool(selected):
    validate_mode(selected)
    commands = ["observe", "context", "plan", "execute", "checkpoint", "restore", "finish"]
    if selected != "code_only":
        commands += ["tool", "batch", "compare_candidates"]
    return declaration(commands, "使用本轮声明的传感器与操作接口控制仿真。")


def enabled_tools(access):
    """目录、受限程序和模型使用同一授权集合。默认不开放经验或宿主记账。"""
    allowed = set(PROFILE.operations)
    if not access.get("trusted_code"):
        allowed.discard("record_model_call")
    if not access.get("task_prior"):
        allowed.difference_update({"search_experience", "save_experience"})
    if access.get("privileged") or access.get("sensors", "rgbd") != "rgbd":
        allowed.difference_update(
            {
                "propose_relative_placement",
                "adjust_view",
                "translate_visible",
                "prepare_grasp",
                "propose_contact_alignment",
            }
        )
    return allowed


def direct_tools(access):
    """即使配置把动作误列为感知，仍由实现侧的分类拒绝。"""
    allowed = enabled_tools(access)
    return {
        item["name"]
        for item in CATALOG
        if item["name"] in allowed and item["category"] in DIRECT_CATEGORIES
    }


DIRECT_CATEGORIES = frozenset(
    {
        "perception_measurement",
        "state_result_check",
        "planning",
        "manipulation_motion_planning",
        "session_control",
        "task_memory",
        "experience_memory",
    }
)


def session_tools(access, *, vla, learned):
    enabled = enabled_tools(access)
    if not vla:
        enabled.discard("run_vla")
    if not learned:
        enabled.discard("execute_learned_policy")
    return enabled


def instructions(enabled, selected="hybrid"):
    """完整示例仅用于具备对应能力的会话。缺能力时保留协议和可用工具名。"""
    from roz.skills import robot_skill

    sdk = protocol(selected)
    required = SUPPORTED - {
        "record_model_call",
        "search_experience",
        "save_experience",
        "run_vla",
        "execute_learned_policy",
    }
    if PROFILE.checks.unavailable or not required <= enabled:
        return "\n".join((robot_skill(), sdk, PROFILE.listing(enabled)))
    # 保留相同的本体与观测说明。交替使用两种入口的长示例只在 hybrid 中提供。
    reference = SDK if selected == "hybrid" else "\n".join((sdk, SIGNATURES))
    if "execute_learned_policy" in enabled:
        reference += "\n可用 execute_learned_policy(policy_id,instruction,goal,gripper,max_steps,tolerance)。"
    return PROFILE.instructions(enabled) + "\n" + reference


class SegmentInterface:
    """动作走宿主估步与令牌授权，量测和同帧对比复用同一个只读入口。"""

    profile = PROFILE
    limit = None
    no_motion = None
    session_tools = staticmethod(session_tools)
    enabled_tools = staticmethod(enabled_tools)
    preflight = staticmethod(coverage)

    @staticmethod
    def run_session(root, **kwargs):
        from .policy import run

        return run(root, **kwargs)

    @property
    def default_operations(self):
        return session_tools({}, vla=False, learned=False)

    def describe(self, selected):
        return model_tool(selected), protocol(selected)

    def dispatch(self, policy, command, payload):
        from .queries import compare_candidates, query_batch

        def invoke(call):
            return policy.handler("tool", call, policy.mode)

        if command in ("batch", "compare_candidates"):
            operation = query_batch if command == "batch" else compare_candidates
            try:
                return operation(payload, invoke)
            except ValueError:
                from roz.runtime.policy import reply

                return reply({"error": "只允许声明的只读查询和有效的候选编号"}, ok=False)
        response, record = policy.handler(command, payload, policy.mode)
        if command == "finish" and response["success"]:
            policy.closed = True
        return response, record


INTERFACE = SegmentInterface()
