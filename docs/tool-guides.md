# 工具操作指南

新增公开操作时按[扩展规范](extension-guide.md)登记适用基准、臂型、输入输出、单位、失败回执和示例。基准私有协议可链接到对应模块，避免重复维护。

先查[基准清单](../src/roz/benchmarks/README.md)。单臂的 prepare_grasp(obs_id, target, pixel_xy=None) 支持独立、批量和受限程序内查询。目标不唯一时返回候选依据，禁止自动下发抓取动作。

按会话 `context` 中实际上报的控制器、工具与观测权限选用。以下方法聚焦工具和传感器，用于理解接口与证据的适用范围。

## 先确认执行模式

默认在线 Agent 以程序回执和当前画面判断结果。视觉段内的抓放、条件和碰撞诊断返回 `NOT_CHECKED`，需要时在程序外单独查询。手动和固定脚本可启用自动检查。两者的[持物几何与诊断范围](../src/roz/tools/README.md#两种执行模式)不同。

## 获取候选与取证

`observe` 读取场景和机器人状态。`capture(camera, resolution)` 取标定图，`measure(obs_id, target)` 返回语义候选。`inspect_candidate(candidate_id)` 按原始 RGB 裁图。比较相似目标时，先回看整张图上的位置关系，再核对裁图中的特征。在线 Agent 可通过 [compare_candidates](../src/roz/agent/README.md#包装相似时对照候选) 一次查看同一帧的 2 至 6 个候选。RGB-D 模式下 `measure_region` 反投影可见深度。纯 RGB 可以用 `triangulate` 对应两张标定图中的同一像素特征。测量记录包含质量、来源和坐标系。

## 抓取候选、控制和随动

`grasp_candidates(candidate_id, geometry="auto")` 先尝试可靠的直立圆柱拟合，再按一般表面提出候选。输出保留双侧截面、可见顶部轮廓或局部口沿等依据。目标仅见薄顶面时，可用同帧周围的实测支撑面估计接触高度。候选仍要复核可达性、避障与夹持结果。`propose_grasps` 接收 `measurement_event` 来读取通用 RGB-D 选区。

配有 PyRoki 的 `JOINT_POSITION` 会话可调用 `plan_motion`。位姿包含 `frame="base"` 或 `frame="world"`、`position` 和 `quaternion_wxyz`。可加 `preview_grasp` 预检下降段。对需要保持朝向的定向位移，使用 `straight=True`，每隔最多 10 毫米复核逆解，启用碰撞检查时同时检查段内碰撞。每段控制后重新取证。受限程序内 `execute(plan_id, max_steps=..., gripper=0)` 跟踪关节轨迹。需要持续闭夹爪时传 `gripper=1`。`gripper("open")` 或 `gripper("close")` 单独开合。移动持物时传入新近观测的 `held_candidate_id`，可见表面之外的碰撞空间需保留不确定性。

夹住可沿约束方向平移的部件后，可将当前指间选区的 `evidence_event` 作为 `contact_measurement_event` 传给直线规划。单段最多 60 毫米，保持闭夹爪。每段后重新取图测量部件相对固定参照的位置，再选择继续或结束。

如果根据本轮观察能判断目标方向和剩余距离，可用 `translate_visible(contact_measurement_event, displacement_world, max_steps=300)` 一次提交 10 至 250 毫米的世界系位移。向量以米为单位。工具在每个至多 50 毫米的短段重新规划和确认随动。中止时结合 `verified_motion_m`、实际末端位置和新画面决定是否续接。

接近一个可见的细长突出部前，可从同一张 RGB-D 图分别选中部件和相邻平面，再调用 `propose_contact_alignment(part_event, support_event)`。结果包含几组候选接近位姿、接触参考位姿和面的外法向。使用 `plan_candidates` 校验接近路径。证据不足或与平面几何不符时返回 `UNKNOWN`。

`check_grasp(before_id, after_id, lifted_id=None)` 衡量选中物体的随动以及是否空抓或掉落。输入应为闭爪后、试抬后的候选。`lifted_id` 用于夹持后疑似掉落时指向先前的成功抬升。具体阈值和结果字段见[抓放实现参考](manipulation.md#怎样选择方向和检查抓取)。

`select_target(candidate_id, instruction_fragment, basis, reference_ids)` 记录任务原句片段和 Agent 的可见依据，返回目标编号。`verify_target(target_id, reference_id, candidate_id, phase)` 依次核对 `before_grasp`、`after_lift`、可重复的 `while_held` 和 `after_release`。外观、位移、开度和同帧其他候选须支持同一实体。抬起薄物体时重点检查可见表面是否随夹爪上升。松爪时允许物体下落，并核对平面位置、外观和落点旁是否有已存在的同类对象。目标语义由 Agent 从图像解释，宿主验证引用和本轮观测连续性。

## 放置检查与动作策略

`placement_candidates(reference_id, candidate_id, relation)` 根据目标可见足迹估计净空。`on` 返回支撑接触点，`inside` 返回容器开口入口，需要再检查实际放置和松爪。`check_place(first_id, after_id, reference_id=..., relation_kind=..., target_id=...)` 比较松爪后间隔至少五步的两帧和最新目的地区域。矩形容器仍可通过 `basket_opening(candidate_id)` 和 `check_place(first_id, after_id, basket_id)` 复核。手动和固定程序的后置条件可以要求 `grasp_check`、`target_identity` 或 `place_check`。

会话配置了 VLA 时，`run_vla(instruction, max_steps=15)` 可在受限程序中接管一小段动作。模型返回后核对实际步数和新观测，再决定继续。权重来源和是否使用基准数据应随运行结果报告。
