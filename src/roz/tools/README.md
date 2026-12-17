# 感知、规划和控制

把传感器数据变成测量、候选动作和带证据的检查结果。

## 相对放置

`relative_placement.py` 只读取当前同帧主相机候选、标定和深度，按可见足迹估算边缘，默认间隔为两物体沿指定方向的半宽之和的 10%，限于 5 至 15 毫米。模型可先用
`propose_relative_placement(reference_id, candidate_id, "right_of")` 取得按优先级排列的基座坐标（米）。
支持 `right_of`、`left_of`、`in_front_of`、`behind`、`next_to` 及 `between`，最后一种需额外传入 `second_reference_id`。
相邻关系按从持物中心移动的距离排序，两者之间取两参照物中心的中点。
支撑高度来自候选附近且不高于参照物顶部容差的实测深度带，缺少可用支撑、证据过期或跨帧时返回 UNKNOWN。遮挡可能使足迹偏小，局部平面也可能来自障碍顶部。
视觉模式下 `place_visible` 在高处转向，使开合轴沿相邻边切向，按旋转后的足迹和夹持偏移计算释放位姿，再从实际停点下探。显式指定物体朝向的任务需另行规划。候选只用于规划，是否满足任务需独立判断。测试见 `tests/test_relative_placement.py`。

## 同帧准备抓取

在线查询 `prepare_grasp(obs_id, target, pixel_xy=None)` 使用本轮 RGB-D。可与目的地 `measure` 同批发出。
像素落入多个候选框、点云不足或轨迹不可达时，返回原因和候选信息，不发动作。
成功时返回接近轨迹与抓取预览。视觉程序中的 `grasp_visible` 可一次性复用同分支、同场景版本、同一有效候选的规划。
接近后按实际末端位置重新规划下探。试抬后查看回执画面，按需测量持物再放置。
视觉执行时，`place_visible` 以可见支撑面上的实测点或开口中心计算释放位姿。
通过点云分位数降低分割边缘混入背景的影响。净空状态为 `NOT_CHECKED`，物体过大、位置不稳或被遮挡时仍可能失败。
缺少可用几何时返回未知。程序外的 `placement_candidates` 仍可单独查询足迹和净空。
验证见 `tests/test_measurement.py`、`tests/test_visual_release.py`。

## 在线 Agent 的运动和诊断

在线视觉决策模式使用 `plan_motion` 或 `plan_candidates` 求运动学轨迹，跟踪使用实时关节读数。
若画面存在歧义，可单独用 `check_collision(plan_id=…)` 查询当前轨迹的采样碰撞，结果供 Agent 判断。
抓取和放置动作后的可见结果从程序回执画面读取，必要时单独查询抓取、放置或可见位移诊断。
本模式下的工具动作通过只表示动作完成，抓放结果标记为 `NOT_CHECKED`。
以下自动检查、闭环确认和前后条件的说明适用于手动和固定脚本的检查模式。

## 设计思路

每帧绑定分支和场景版本。机器人运动后，旧点云与轨迹不再用于新动作。默认只检查观测到的障碍和机器人自身，未知空间无法保证无碰撞。

## 阅读顺序

从 [工具表](../runtime/robot_api.py) 查工具名，再进入 Sensing.capture、measure_region 或 SensorMotion.plan。

- [sensing.py](sensing.py) 保存图像、深度和标定，检查观测时效。
- [perception.py](perception.py) 分割可见区域并反投影点云。
- [candidate_image.py](candidate_image.py) 按当前候选的像素框裁出原图局部，保留观测来源。
- [planning.py](planning.py) 数值逆解和关节路径搜索。
- [control.py](control.py) 在观测模型中跟踪和复查轨迹。
- [checks.py](checks.py) 将条件交给对应的证据检查函数。
- [learned.py](learned.py) 校验学习策略并限制控制步数。

## 接口与调用

宿主调用 `session.tool("capture", {"camera": "agentview"})`。支持 RGB-D 的环境返回 capture_id、标定和文件引用。后续测量需使用当前帧，不能把 UNKNOWN 当成抓取成功。

同一分支中 RGB 图像摘要和分割短语完全相同时，[measurement.py](measurement.py) 可复用近期的语义掩码。每次都用当前帧的深度和标定生成候选与证据，运动后旧候选仍会失效。回执中的 `reused_segmentation` 记录是否复用。

## 依赖方向

传感器和机器人模型来自环境适配器。轨迹和学习策略都经会话扣费，不能直接推进仿真。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期旧帧失效。未开启原生环境时会跳过物理仿真用例。

```bash
python -m unittest discover -s tests -p 'test_region_grasps.py' -v
```

## 同一帧测量多个目标

[measurement.py](measurement.py) 通过 [sam3.py](sam3.py) 发送 RGB 图和文字。独立的 [sam3_service.py](sam3_service.py) 串行处理图像，请求不包含深度、仿真真值或资产标识。[实测记录](../../../MILESTONES.md)列出了漏检和误检。不要默认取第一项。

宿主保留拍摄时的标定，用光轴深度将每个实例的像素中心反投影到基座坐标系。参考位置是可见点云的逐轴中位数。当前试用门槛为至少 16 个有效点且有效比例达到 50%，还需在真实画面上验证。缺少深度、标定不可靠或深度不足时只返回二维掩码。

```python
from roz.runtime.client import Client

client = Client()
obs = client.call("observe")
result = client.call("measure", obs_id=obs["obs_id"], target="blue cup")
for item in result["candidates"]:
    print(item["candidate_id"], item["quality"], item["visible_reference"])
```

需将 ROZ_SESSION 设为当前宿主地址，任务配置中 sam3_socket 指向分割服务的绝对路径。
相同 obs_id 可再次测量其他目标。只有状态 PASS 且候选列表为空时才表示没有匹配项。UNKNOWN 表示观测过期或服务不可用。
`Measurements.for_planning(candidate_id)` 拒绝跨分支、过期和缺少三维数据的候选。

`Client.call("inspect_candidate", candidate_id=...)` 或 `roz inspect-candidate --run 运行目录 --candidate-id 候选编号` 返回 `artifacts.rgb`、原图裁切框和证据编号。在线 Agent 同时收到 PNG。该操作仅使用当前 RGB 像素，兼容 RGB-only。裁图的 PASS 表示文件可用，身份仍需结合任务指令及可见细节确认。推进动作、换分支或原图缓存淘汰后，重新取图测量。

```bash
python -m unittest discover -s tests -p test_measurement.py -v
```

测试使用固定掩码和已知标定，不加载模型。


启动[分割服务](../../../docs/installation.md)并配置原生渲染后，可以复测独立的标定场景。下面两项测试实际使用 MuJoCo，其中双杯测试会调用本地 SAM 3。

```bash
ROZ_SAM3_SOCKET="$HOME/.local/run/roz/sam3.sock" python -m unittest discover -s tests -p test_sam3_native.py -v
```

预期两个蓝杯有各自的掩码，标记中心的两次测量相差不到 3 毫米。没有服务地址时跳过。

## 直立圆罐的抓取候选

[几何拟合](cylinder.py)读取当前分支的原始基座系点云，核对文件摘要。在靠近顶部的 3 毫米截面上拟合圆，剔除局部离群点，检查圆弧覆盖范围和拟合误差。可见高度小于 30 毫米或直径加 6 毫米开口余量超过夹爪上限时拒绝生成候选。

```python
# 先根据画面、置信度与候选框选定物体，以下假设 selected 是选中的候选。
proposal = client.call("grasp_candidates", candidate_id=selected["candidate_id"])
if proposal["status"] == "PASS":
    for pose in proposal["candidates"]:
        print(pose["yaw_deg"], pose["approach_pose"], pose["grasp_pose"])
else:
    print(proposal["reason"])
```

生成的四个方向为 0、45、90、135 度。位置单位为米，姿态四元数顺序为 wxyz。抓取中心位于上半段，接近位置在罐顶正上方。此处 PASS 只说明几何可用。可达性、碰撞和实际夹持均需后续检查。

```bash
python -m unittest discover -s tests -p test_cylinder.py -v
```

设置 ROZ_TEST_LIBERO=1 和 ROZ_SAM3_SOCKET 可额外验证原生场景双视角拟合误差小于 3 毫米、规划不计动作、运动后拒绝旧候选。

## 规划、运动和开合

在任务配置中选择关节控制器，并按[安装说明](../../../docs/installation.md)启动 PyRoki 和 SAM 3。调用关系如下。

1. 运行层把 `plan_motion(target_pose)` 交给 [SensorMotion](control.py)。目标须显式声明基座系或世界系，只有当前 RGB-D 和独立硬件模型同时可用才规划。
2. [pose_ik.py](pose_ik.py) 用机器人根坐标把目标转到硬件坐标系。[PyRoki 服务](pyroki_service.py)接收串联运动链、起始关节和目标位姿。[求解器](pyroki_solver.py)优化位置、旋转、限位和相对起点的关节变化。宿主复算起点和终点，目标位置误差超过 2 毫米或姿态误差超过 0.02 弧度时拒绝生成轨迹。
3. [obstacles.py](obstacles.py) 用体素筛选附近点，再逐点检查包含测量误差的距离。[support.py](support.py) 从大面积水平点估计支撑面，检查机器人活动部件是否触及桌面。普通位姿先试关节直线插值，必要时使用双向路径搜索。指间可以容纳目标，位姿规划按手掌和手指的实际碰撞外形检查。独立的 `plan_joint_path` 另检查末端球形范围的可见性。
4. [approach.py](approach.py) 对已选的抓取位姿单独处理。接近后重新测量，再选同一朝向的抓取位姿。每隔不超过 10 毫米求逆解。只有本次测得的目标点附近允许与手指内侧轻触，手掌、指背和其他障碍仍须避让。
5. [tracking.py](tracking.py) 复核分支、场景版本和起始关节，超过 0.012 弧度返回偏差，实际动作数为 0。每步用实际编码器复核采样路径。LIBERO 与 Robosuite 的编码器更新沿用已加载的机器人模型。仅在同一障碍图且采样关节位置与非臂编码器均一致时复用检查结果。位姿跟踪最多复用 25 步的障碍图。非特权 RGB-D 关节路径在开爪指令、开度至少 75 毫米且无持物或接触声明时最多复用 5 步，其余情况逐步刷新。复用时遇到未知或碰撞疑点会先停下原地补拍，重查仍有疑点则停止本段。最终检查关节停稳、末端位置和姿态。遮挡区域和所持物体的隐蔽表面仍未知。

[scene.py](scene.py) 对同一障碍图内标定、深度误差和实际深度一致的帧复用点云过滤，保留每帧证据编号。[obstacles.py](obstacles.py) 用体素索引取得保守候选集合，再沿原顺序核查各体素包围盒和实际表面距离。

没有携带物体或接触声明的关节路径搜索，可以复用同一场景中关节值完全一致的采样检查。相机帧、分支、场景版本、模型、支撑面检查模式或编码器变化后重新检查。起点和终点仍返回完整诊断，已有的路径采样密度、执行复核及预算检查照常执行。

以下片段在 `roz exec` 的受限程序里使用。变量 pose 由当前帧的候选选出。执行轨迹时保持夹爪指令。[gripper](gripper.py) 另行开合并计步，开度稳定无法证明抓住了物体。

```python
plan = plan_motion(pose["approach_pose"])
assert_true(plan["status"] == "PASS")
result = execute(plan["plan_id"], max_steps=200)
```

可检查 `result["actual_steps"]`、`opening_m`、`position_error_m` 和 `reason`。开合接口为 `gripper("open")` 和 `gripper("close")`。终端的 `roz exec` 提交整段程序，脚本内的 `execute` 只跟踪一条已规划轨迹。

在空爪的自由空间接近位，用 `gripper("preset", max_steps=42, opening_m=目标开度)` 缩小指间宽度。工具保持关节目标，每次发出短指令后用编码器复核，差值在 6 毫米以内时返回实际开度。预设后用新观测规划，跟踪时传入 `gripper=0` 保持开度。闭爪与抓持核对另行执行。

### 短距微调和补拍

在受限程序中调用 `adjust_view(target_pose, camera, held_candidate_id=None, max_steps=70)`。目标位姿使用基座系或世界系，单次上限为 60 毫米、12 度。持物时提供本轮已核对的候选。短路径只有一次逆解和直接路径采样，未通过时保留原因供程序判断。执行回执给出实际步数和新观测编号。

[view_adjustment.py](view_adjustment.py) 生成短路径并补拍，[placement_view.py](placement_view.py) 根据持物和容器在当前图像上的相对位置尝试补齐视野。新图必须重新核对持物和放置区域。历史点云只用于定位需要取证的区域，当前未测到的障碍仍不能按净空处理。局部微调的规划边界可用 `python -m unittest discover -s tests -p test_view_adjustment.py -v` 检查。

### 空爪视觉短下探与末次放置

[visual_descent.py](visual_descent.py) 只处理原抓取轨迹已在夹指估计余量处停止的情况。用当下图像核对目标、夹爪开度和局部表面，再沿原下降方向分段续接。继续期间保持空爪，正常检查仍覆盖其他部位与实际的几何交叠。每段目标取在当前末端下方最多 10 毫米，目标发生位移或当前图无法确认时退出。

最后一件通过 `place_visible(..., withdraw_after_release=False)` 或 `transfer_visible(..., withdraw_after_release=False)` 放置后直接原地确认稳定。继续操作另一件物体时沿用默认撤离。

### 闭环抓放与多候选规划

[closed_transfer.py](closed_transfer.py) 使用本轮 Agent 选定的两个可见候选和放置关系。先用 `select_target` 登记目标并准备空爪。简单抓放可以在同一受限程序内完成。

```python
result = transfer_visible(target_id, candidate_id, destination_id, "on", max_steps=1000)
```

`result` 包含总体状态、停止环节、实际动作数和已完成的 `grasp`、`place` 回执。抓取证据通过才执行放置。程序后置条件用 `place_check`。涉及不同阶段或恢复时，可独立调用 [closed_grasp.py](closed_grasp.py) 与 [closed_place.py](closed_place.py) 提供的工具。

```python
result = grasp_visible(target_id, candidate_id, max_steps=600)
result = place_visible(target_id, held_candidate_id, destination_id, "on", max_steps=500)
```

抓取提出候选、接近并按新观测对齐，闭爪后用实测表面的随动包络限制短距离试抬，抬升后检查身份和随动。通过后返回 `held_candidate_id`。放置接收当前持物证据及已选目的地，使用 `on` 或 `inside`，携带、松爪后重取两帧并核对稳定性。后置条件分别使用 `grasp_check` 与 `place_check`。回执给出停止环节、实际控制步、逐项证据与判定。目标模糊、可达性不足或夹持异常时停止，由 Agent 查看该次反馈。

闭环抓取的单条接近轨迹最多跟踪 400 步，实际可用步数仍受组合工具剩余步数和会话动作余量约束。轨迹到位即结束，执行期间继续核对碰撞。400 步是依据黄油入篮复测中耗尽 230 步、重规划后用 334 步到达的记录设置的暂定值。

无接触的开爪位姿跟踪用编码器判断当前航点误差是否继续收敛。持续停滞时原地刷新一次观测，仍未收敛才停止，回执保留已执行动作和航点。接触、持物与逐步碰撞检查继续使用各自控制规则。

接近候选在现场先比较关节转角，再做避障和下降预检。声明两指对称的夹爪可将同一抓取姿态绕接近轴旋转半圈，以另一侧的腕部朝向接近。[tracking.py](tracking.py) 合并开爪自由空间和抬升搬运路线中的同线相邻航点，保留转折和末端到位复核。实际执行仍逐步核对碰撞并记录跟踪航点数。

普通空爪抓取接近在控制器声明对称关节增量后，可以连续跟踪精确共线的航点。每步按同一比例缩放各关节指令，从实测关节位置到本次指令目标采五个姿态做碰撞检查。既有节奏预估可触发时沿用原航点进度。轨迹转折、接触规划、持物和末端到位复核按各自规则执行。

下降执行被实测障碍拦停时，闭环在尚未闭爪、同一目标可重新确认的情况下，最多检查并执行一次上撤。之后按当前测得的抓取候选重新选接触位姿。相近抓点可以换腕部朝向，原下降位姿从该次候选中排除。回执保留拦停、撤离和候选检查的各自证据。

接近后原机位无法确认目标时，补核另一个已标定机位。外观差异处于边界时，静止目标的两个观测须达到至少 80% 的双向表面重叠，并照常排除相似候选。跨视角匹配仍须通过实际下降轨迹的接触预检。

搬运到位及松爪后可用另一相机复核。原分割短语没有产生可核对的候选时，按顺序尝试删去中间修饰词和只保留末词。每次候选都使用原目标身份、位置、外观和开度规则核对。松爪后仍需两帧确认稳定的篮内或支撑面关系。

[destination_identity.py](destination_identity.py) 可核对同一分支在不同机位观测到的同一静止容器。两边各自需要足量的三维近邻和像素深度证据覆盖共同表面，投影到明确净空的点作为反证。出现多个符合的候选时停止。新观测确认身份后，当前图像仍须提供足以拟合口沿或支撑面的深度。

多个物体共用一个静止容器时，后续的 `transfer_visible` 或 `place_visible` 可以沿用同一分支先前的 `destination_id`。[destination_preparation.py](destination_preparation.py) 读取原始参考帧并在后台准备区域几何。从当前标定一致的 RGB-D 图像复核原参考区域，符合原有深度和颜色条件才复用。容器移动、被遮挡或已放入的物体改变参考区域时，用本轮新测量核对，碰撞与松爪后的稳定性检查照常进行。

位姿变化时，[destination_reprojection.py](destination_reprojection.py) 将旧口沿投影到当前深度。每条边的两端都须有足量同深度采样且无明显净空反证。使用当前深度重新拟合口沿，中心、高度和边缘仍相合才复用。视角遮挡使一段边界缺证据时，继续走本轮常规测量。

[approach_recovery.py](approach_recovery.py) 在空爪接近已执行部分动作，且触发停滞、跟踪步数上限或按已到航点推算明显超出上限时，最多尝试一次局部改路。沿用原 `target_id`，现场重新取图并复核唯一身份，确认夹爪全开后从当前姿态规划一个不同的接近位姿。预算充足时，首次跟踪预留改路和后续抓取所需步数，备用轨迹最多跟踪 160 步，并给后续下探、闭爪和试抬保留至少 100 步。安全检查照常执行。证据不足或改路失败，回执保留原跟踪失败和本次恢复的证据编号。

下降时指部的 RGB-D 障碍报警可触发一次更高分辨率的补拍。复核目标、开度和原接触面后，从停止处按完整碰撞检查重规划余下下降。试抬规划被拒并重新开爪后，闭环可根据本轮实际到达的原下降轨迹及当前观测，先检查一次沿原朝向向上退让。其他障碍照常参与碰撞检查。

抓取候选的下降预检后，[lift_preview.py](lift_preview.py) 用同帧 RGB-D 实测点粗筛试抬与短撤净空。存在边界风险时最多多比较一个候选。闭爪后按实际可见物面和夹爪状态规划、核对并执行试抬。 两个下降预检均通过且试抬证据同样不足时，若另一条已检查接近轨迹的累计关节位移显著更短，则可采用该轨迹，仍需按实际到位状态复核。

下降前补拍的另一视角须通过外观和双方点云重叠核对。闭爪后只有与接触前原帧、闭爪后观测都一致的局部点才补入试抬包络。这样能保留后来被夹指遮挡的部分表面，且不改变碰撞检查的余量。

[trial_lift.py](trial_lift.py) 用双视角凸包区分试抬起点的实际包络与净空余量。当少量点在实测凸包外且阻挡只来自净空余量时，可尝试一次向上并持续增大间距的短撤。短撤与后续试抬都经过轨迹采样，短撤终点必须恢复完整净空。移动后复核采用支持的最高分辨率。短试抬只有在目标和末端均实际升高、开度稳定、低处表面随动且前后在夹爪坐标系中有充分重叠时才确认抓持。

短撤到位由独立的航点误差和净空复核确认。若抬升高度不足时又被持物边缘点拦停，原位重新测量一次。只有当前点与原抓持表面一致、且移动前的标定深度支持该处净空，才能作为随动证据继续试抬。恢复后的抓持仍由抬升前后的实际观测确认。

闭环可在同一实测接触位置比较较浅、中间和较深的夹取高度。浅抓的预估开口至少为 30 毫米、实际稳定开度又小于等于 4 毫米时，先开爪并重新核对同一实体，再预检保持夹取轴、至少深 3 毫米的候选。未获得通过避障检查的路线时回传当前失败阶段。

[visual_progress.py](visual_progress.py) 的 `visual_relative_motion` 使用动作前后同一视角、每帧两个局部测量的事件编号，估计对象相对参照物的位移。程序可调用 `check` 后声明 `visual_progress`，宿主核对结果是否来自当前程序及现场。局部表面不可用或位移处在判定边界时返回 `UNKNOWN`。

局部测量记录保留相机名称。较早的原图退出内存缓存后，运行层仍可用同分支的已记录测量核对位移，末帧须对应当前现场。

已夹稳的局部可在一个受限程序内调用 `translate_visible(contact_measurement_event, displacement_world, max_steps=300)`。输入是当前指间的局部测量及世界系位移向量（米），总长 0.01 至 0.25 米。工具把位移拆成至多 0.05 米的短段，每段复用定向碰撞规划与关节跟踪。新深度比较同一表面随动与静止两种解释，随动证据成立后才重新测量并继续。回执给出停止环节、实际动作和已确认位移。若已执行动作后出现无碰撞的位移停滞，工具就地补拍并尝试更新已确认位移，仍返回 `UNKNOWN`。任务终态另行核对。

当前分辨率的点云无法支持抓取候选时，闭环在原地用相机已声明的最高分辨率补采一次。新掩码须通过同一目标复核才用来拟合接触几何。已使用最高分辨率或新取证仍不足时，返回停止环节供 Agent 决策。

如果竖直试抬在规划时被拒绝，组合程序可以在原支撑处松爪。撤离需按当前障碍图规划并执行，再用新图核对同一目标，最多换一个接触位置重试。已执行过试抬的失败继续按实际反馈处理。

对可见局部薄边，[surface_grasp.py](surface_grasp.py) 记录内外两侧在同一切向位置的连续实测长度 `bilateral_support_m`。[closed_grasp.py](closed_grasp.py) 优先使用有至少 8 毫米共同支撑的候选，同等级再比较距离和腕部转动。证据较少的候选仍可参与规划。下降预检、闭爪后观测和实际试抬各自判断是否通过。

多候选持物规划遇到起点碰撞时，复用同一物体在当前姿态的起点回执。其余共用该起点和包络的候选记录为「未检查」。不同持物、不同接触前提和终点碰撞仍各自检查。

携带时若新图复核后依然仅报起点持物碰撞，[payload_clearance.py](payload_clearance.py) 可为当前双视角包络计算一次同向短移。起点所有相关点须在实测表面及其测距误差以外，且共享可分离方向。仅该组起点实测点可以暂时落在附加净空带内。新点、机械臂和支撑面仍照常检查，短移终点须恢复完整净空。完成后重新核对持物和目的地，再规划搬放路径。

[carry_route.py](carry_route.py) 用本次测得的持物尺寸为横移生成抬升、横移、下降的候选路线。各段在同一障碍图上通过关节和碰撞采样后才组成一条可执行轨迹。执行仍用实时编码器和定期 RGB-D 更新核对。抬升已通过的目标可用搬运过程中两次观测的随动证据复核局部点归属，历史静态点保留在障碍图中。已核对持物后遇到路线受阻，可从实际停点重新检查相同落点的抬高路线。

手工调用 `plan_motion` 时须显式声明 `frame`。末端观测的世界坐标用 `frame="world"`，测量点云的基座坐标用 `frame="base"`。两者都通过同一逆解和碰撞检查。夹取工具生成的候选应原样传入。

对已夹住的可见部件，可先在当前图像用 `measure_region` 圈选指间表面，再把它的 `evidence_event` 传给 `plan_motion(target_pose, straight=True, contact_measurement_event=事件号)`。每段最多 60 毫米，保持当前朝向，全程用 `execute(plan_id, max_steps=步数, gripper=1)`。接触许可只覆盖与已选局部重合的实测点及夹指内侧，掌心、指背和其他障碍仍走原碰撞检查。开度变化、场景版本失效或缺少可见接触证据时返回异常。执行后从新图像核对部件相对固定参照的位移。

到达接近位后，从看得清部件与相邻面的同一张当前图重新测量两个选区，调用 `propose_contact_alignment(part_event, support_event, phase="engage")`。工具沿可见长轴比较入位点，并用实测腕部朝向筛出相邻倾角。返回 `suggested_opening_m` 和至多六个 `contact_pose`。预设开度后刷新图像并重新生成候选，再用 `plan_candidates` 和 `execute` 做常规避障；闭爪后检查开度和部件随动。

[contact_alignment.py](contact_alignment.py) 从同一帧的两个独立选区估计细长部件长轴与相邻面外法向，用这两个方向生成接近和接触参考位姿。`propose_contact_alignment(part_event, support_event)` 返回的候选需要用原规划器逐条验证。末端位姿的首个逆解如果在终点触发实测碰撞，规划器也可从机械臂运动链的局部零空间换臂形。每个备选沿用同一末端目标、关节限位和避障检查。

[obstacles.py](obstacles.py) 先用占用体素和机械臂连杆包围盒定位近处深度点，再用机械臂碰撞网格的支撑平面排除肯定超出测距误差的点。平面由独立机械臂模型的完整网格计算，剩余点仍调用原生距离查询。该筛选用于规划和跟踪，保持碰撞余量和采样间距。

同一场景下比较多组关节位置时，`check_collision` 复用标定点云和占用索引，每组关节仍在独立的碰撞状态下核对。只要图像、编码器、分支或场景版本有变化，就重新建图。回执记录是否复用了障碍几何。

脚本内组合视觉、运动和检查的做法参考 Fast-RUA 第 3.1 节。Roz 的任务语义仍由本轮 Agent 根据可见观测选择，控制与判定沿用本仓库接口。[Fast-RUA](https://arxiv.org/html/2612.06021v2#S3.SS1)

[destination_preparation.py](destination_preparation.py) 在抓取开始时把选定目的地的已校验点云交给后台线程，拟合支撑面或开口。放置前用同一相机的当前 RGB-D 检查原掩码区域。持物补拍改变了分辨率时，可以用同一分支、同一场景版本且沿用原标定的已有帧复核。后台未完成、没有匹配标定、发生遮挡或深度与颜色变化时，沿用当前帧走常规分割。分割后的部分可见候选可用与原表面的密集空间重叠确认身份。线程只处理复制的点云。放置仍使用当前持物观测、避障检查、释放与最终两帧复核。事件记录实际采用的帧、重叠时间、使用或回退。

物体遮住部分承托面时，[place_check.py](place_check.py) 可以把原支撑点投影到松爪后的两帧深度图。只有两帧各自都看见足够的原表面，且其余投影深度可由前方遮挡解释，才用原支撑范围核对落点。回执记录两帧各自的可见与遮挡比例。

抓放程序的下降轨迹到达步数上限时，若已进入末端误差邻域且没有碰撞回执，会先取新图核对同一目标和原接触面，再用当前关节读数检查到原终点的一段短轨迹。续接使用本轮剩余动作预算，最多八步，仍须通过原有到位复核后才闭爪。碰撞和观测不足保持各自的停止结果，回放中可查看两段执行回执。同相机下遮挡导致可见高度变化时，只有横跨目标表面的双向近邻证据足够且候选唯一，才确认目标仍在原位。

`plan_candidates` 接收至多六个按优先级排列的 `plan_motion` 参数对象，返回第一条通过的轨迹和候选尝试记录。规划器对分支、场景版本、帧集、硬件及当前全部编码器相同的候选复用 RGB-D 点云、占用索引与支撑面。接触许可、持物包络和用于碰撞计算的机械臂状态按候选分别建立。场景运动或重取图像后重新建图。旧轨迹仍受执行时的场景、关节起点及动作预算检查。

### 持物移动（开发中）

闭爪后重新观测并选定目标。调用 `plan_motion(target_pose, held_candidate_id=当前候选编号)`，其中 target_pose 是抬升或转移的基座系位姿。[payload.py](payload.py) 比较指间开度与实测表面，建立随夹爪移动的圆柱估计。若可见点不足、开度明显变化、倾斜过大或遇到障碍则停止。此方法只适用于直立圆柱，不能证明目标已经被抓起。指间与固定障碍的分离仍有误报。

```bash
python -m unittest discover -s tests -p test_payload.py -v
```

预期外部障碍、靠近桌面和倾斜都能触发检查。夹爪失去开度或目标表面不可见时，拒绝继续持物规划。

### 怎样选择方向和检查抓取

在受限程序里，先给同一候选的两种位姿，预检接近和下降。预检不推进环境，成功只签发接近轨迹。接近后视角会变化，必须重测、重新选取同方向的候选并规划下降。腕部新发现的障碍仍能阻止执行。

```python
plan = plan_motion(g["approach_pose"], preview_grasp=g["grasp_pose"])
if plan["status"] == "PASS":
    result = execute(plan["plan_id"], max_steps=280)
```

[grasp_check.py](grasp_check.py) 的 `check_grasp(before_id, after_id, lifted_id=None)` 接收 **测量候选编号**。前两项取自闭爪后与抬升后的同一相机，末帧必须是当前场景。若有第三次观测，用 after_id 指最后一帧，lifted_id 指已抬升的中间帧。检查只复用历史帧的测量与编码器，不使历史规划重新生效。

- 夹爪上升至少 40 毫米，可见目标上升至少 30 毫米，位移差不超过 25 毫米且指间开度稳定，返回 PASS / lifted。
- 指间闭空且目标留在原处，返回 FAIL / empty。已证实随动、随后相对下落且指间闭空，返回 FAIL / dropped。
- 多个同名候选、跨分支、遮挡或证据相互矛盾时返回 UNKNOWN。目标身份来自分割和描述，不能替代原生判定。
- 持物运动中，可用独立相机在 1.5 毫米内的三个近邻复核罐沿。核对同一候选随夹爪抬升后，对照抬升前的局部轮廓和当前双视角实测表面。闭环试抬已有的障碍图按源帧保留，复核时用它排除原先就存在的固定障碍。图中已用当时的编码器和独立机器人外形剔除机械臂自身点。双视角证据齐全时，当前的两个近邻须落在按测量不确定性计算的 2.5 至 3.5 毫米内。只有包围可见表面的局部点需要计算这些近邻。确认点计入随动包络，未匹配点继续参与静态碰撞检查。
- 试抬起点遇到掩码边缘时，同时核对双视角的持物表面、包络内的局部近邻和接触前深度。边缘点投影处的九个历史像素须都有测距，且整片支持净空或已选目标的连续表面。证据缺失或与固定障碍重叠的点继续参加碰撞检查。
- 宽物体的可见表面中位点可能离夹爪较远。目标身份、抬升幅度、随动和夹爪开度已有证据时，可按需复核两帧在指间附近的目标实测点。两帧各需至少 18 个点。

### 怎样确认放置

[basket.py](basket.py) 的 `basket_opening(candidate_id)` 在顶部高度带拟合旋转矩形，要求四条边都有实测点、中心没有明显遮挡。返回基座系口沿中心、水平轴、内外半尺寸和各边支持点数。只适用于水平的矩形容器。

[place_check.py](place_check.py) 的 `check_place(first_id, after_id, basket_id)` 需要松爪后同一相机对目标的两次测量，至少相隔五个动作步。容器和末次目标必须属于当前场景，两者可以来自不同机位。两次目标可见表面位移不超过 6 毫米、各有至少 95% 的点位于开口内且低于口沿 5 毫米才判 PASS。明显在外返回 FAIL，靠边、移动中、遮住或缺少证据返回 UNKNOWN。视觉方法不能证明隐藏部分已经稳定。

程序的后置条件可写 `{"kind":"grasp_check"}` 或 `{"kind":"place_check"}`。宿主只采纳本段最新且未过期的检查。两种回执的 `task_target_identity` 均为 `NOT_CHECKED`。其中的 PASS 只说明传入的可见表面满足对应条件，Agent 仍须根据图像核对任务目标。运行 `python -m unittest tests.test_grasp_check tests.test_place_check tests.test_payload`，核对随动、脱离、容器内外和拒绝路径。

[组合脚本示例](../../../examples/can_to_basket.py) 是特定开发任务的受限程序，不载入默认 Agent。规划位姿变化时，持物表面在夹爪局部坐标系中保持固定，再转换到新位姿检查与掌心及臂的距离。原始场景点云不变，静态障碍仍留在原位置。

## VLA 短段接管

`run_vla(instruction, max_steps=15)` 由受限程序调用。任务配置填写 `vla_socket` 后可用。未配置服务、服务异常或权重身份校验失败时返回 UNKNOWN。依赖见安装说明，已验证结果见里程碑。

- [vla_protocol.py](vla_protocol.py) 按 RLinf 的 LIBERO 输入约定转换两张 RGB、末端位姿和夹爪编码器。
- [vla_service.py](vla_service.py) 校验权重和归一化文件并加载模型，在独立环境中一次推理一个动作块。
- [vla.py](vla.py) 取同一时刻的双相机帧，记录推理输入证据、耗时和模型的峰值分配显存。逐动作检查宿主停止和预算。
- [vla_action.py](vla_action.py) 在 OSC_POSE 下直接采用控制器边界，在 JOINT_POSITION 下先应用同版本 OSC 缩放，再根据当前末端位姿求逆解。每条动作最多扣一个环境步。逆解失败时交还控制。

```python
result = run_vla("pick up the alphabet soup can", max_steps=12)
```

返回实际执行步数、停止原因、最新观测和推理事件编号。调用位置要由当前画面和阶段目标决定。需要判断是否抓起时，再用该次观测与较早观测核对。LIBERO 的原生 done 携带任务成功，因此在运行中只检查可公开的环境步数上限，原生结果由封存器读取。

在仓库根目录运行 `python -m unittest tests.test_vla` 验证图像朝向、轴角、预算截断及取消。原生单步、长期动作和配对指令的实测见里程碑。
目标实例、目的地关系和控制器对应的调用顺序见[工具操作指南](../../../docs/tool-guides.md)。
