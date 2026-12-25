# 感知、规划和控制

[自动检查](../checks/README.md)　自动检查由执行点调用。可选诊断继续通过工具注册。

**扩展入口**　先按感知、规划、操作、检查确定归属，再核对臂型。按需使用 common、single、multi 子目录。新增公开操作时补本页示例和[工具指南](../../../docs/tool-guides.md)，同时检查[运行层](../runtime/README.md)的登记与拒绝路径。 见[扩展规范](../../../docs/extension-guide.md)。

Roz C 的在线评测从[评测入口](../../../README.md#实际跑-libero-pro-benchmark)启动。每个会话独立保存图像、标定、候选编号和动作回执。这里介绍一次抓放如何经过工具层。具体几何、阈值和失败恢复见[抓放实现参考](../../../docs/manipulation.md)。

## 新增工具从哪里开始

[感知](perception/README.md) · [规划](planning/README.md) · [操作](action/README.md) · [检查](verification/README.md) · [内部函数](../functions/README.md) · [基准配置](../benchmarks/README.md)

`_compat/` 只兼容旧模块名，禁止添加实现。名称变化时确认旧导入与新模块指向同一对象。独立服务保留原命令。部署代码应安装当前工作树或以其 src 为首个导入目录。

## 从 Agent 请求到动作

1. [RobotBroker](../agent/codex.py) 接收模型请求。[queries.py](../agent/queries.py) 将 `compare_candidates` 拆成一组只读的 `inspect_candidate` 查询。模型结合全景与局部图判断身份，调用 `select_target` 记录依据。
2. [运行层](../runtime/robot_api.py) 按权限分派工具。[sensing.py](perception/common/sensing.py) 采集图像和标定，[measurement.py](perception/common/measurement.py) 通过 [SAM 3](perception/common/sam3.py) 分割目标，再用当前深度计算可见点云。编号只在相应会话、分支和有效场景中使用。
3. [prepare.py](planning/single/prepare.py) 根据当前候选准备接近轨迹。候选不唯一时先补充证据，必要时用 [adjust_view](action/single/view_adjustment.py) 补拍。[control.py](planning/single/control.py) 组织逆解与轨迹规划，[tracking.py](action/single/tracking.py) 根据实际关节读数跟踪轨迹。控制步由会话计入预算。
4. [grasp_visible](action/single/closed_grasp.py) 和 [place_visible](action/single/closed_place.py) 分别处理抓取与放置。动作结束后再看新画面和回执。任务是否通过由宿主封存后的原生终局决定。

## 两种执行模式

| 项目 | 默认非特权在线 Agent | 手动或固定程序的检查模式 |
|---|---|---|
| 计划 | Agent 侧的规划查询关闭自动碰撞检查，视觉程序内规划默认也关闭 | 默认使用已观测障碍、机器人模型和适用的持物几何 |
| 搬运 | 传入当前持物候选用于定位，不能由此推断已检查负载碰撞 | 开启检查时优先拟合圆柱，也可使用实测表面包络 |
| 诊断 | 程序外的轨迹碰撞诊断返回 `payload_checked=False`，不含持物几何。视觉段内的 `check`、`check_collision`、`check_grasp`、`check_place` 返回 `NOT_CHECKED` | 按提交的条件与可用观测核对 |
| 结果 | 读动作回执和新图，必要时继续取证 | 分别查看程序是否退出、条件是否成立和原生评分 |

[runner.py](../runtime/runner.py) 在程序执行期间设置视觉模式。[control.py](planning/single/control.py) 的 `_check_collisions` 决定是否启用自动检查。即使开启检查，未知空间和遮挡部分也无法保证无碰撞。详见[持物移动与碰撞检查](../../../docs/manipulation.md#持物移动与碰撞检查)。

## 闭环抓放与多候选规划

已选定一个目标和一个目的地时，可在已准入的受限程序中调用 [transfer_visible](action/single/closed_transfer.py)。下例的三个编号必须来自当前会话。

```python
result = transfer_visible(target_id, candidate_id, destination_id, "inside", max_steps=1000)
```

支持 `on` 和 `inside`。抓取和放置共享该段预算。视觉模式下，抓取后若无法唯一定位可用于放置的持物候选，会在 `locate_for_place` 返回 `UNKNOWN`。此时根据当前画面重新定位，确认后接着放置，避免重复抓取。按需选择 [plan_candidates](planning/single/control.py) 比较可行轨迹。轨迹候选与物体身份候选是两类不同的输入。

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

## 同一帧测量多个目标

[measurement.py](perception/common/measurement.py) 通过 [sam3.py](perception/common/sam3.py) 发送 RGB 图和文字。独立的 [sam3_service.py](sam3_service.py) 串行处理图像，请求不包含深度、仿真真值或资产标识。定位相似包装时，按[视觉复核示例](../../../artifacts/acceptance/libero-pro-40-history.md#两道识别题的实测画面)比较候选，避免按分数直接取第一项。

宿主保留拍摄时的标定，用光轴深度将每个实例的像素中心反投影到基座坐标系。参考位置是可见点云的逐轴中位数。默认质量门槛为至少 16 个有效点且有效比例达到 50%。缺少深度、标定不可靠或深度不足时只返回二维掩码。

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

## 验证与扩展

在仓库根目录使用项目虚拟环境执行以下测试，核对持物几何、视觉释放、相对放置与候选图片编号。

```bash
python -m unittest tests.test_payload tests.test_visual_release tests.test_relative_placement tests.test_codex_policy
```

仿真与服务依赖见[安装说明](../../../docs/installation.md)。[VLA](action/single/vla.py) 和[学习策略](action/single/learned.py) 是可选入口，当前 40 题配置未启用。原生用例的环境条件见[测试说明](../../../tests/README.md)。
