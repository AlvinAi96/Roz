# Roz 开发进度

## 2026-12-25 · roz1.1 基准配置、工具和 Skill 分层

[验收记录](docs/roz1.1-review.md) · [新增能力](docs/extension-guide.md) · [信息接入检查](docs/information-access.md)

从 c2ed19a 分支开发。四套基准按配置装配主策略、专属补充与操作清单。默认测试 367 项通过、25 项跳过，跳过项分环境补测后均有通过记录。另有 5 项 BEHAVIOR 独立检查通过。本轮未运行在线策略评测。

## 2026-12-25 · 四套评测的信息使用检查

- LIBERO-PRO 改为独立机器人模型计算末端和手眼相机位姿。默认观测不再组装物体和区域真值。RoboTwin 去掉固定工作区下限，按铃、按闹钟和订书机保留独立的过程判分，不提前停机。
- RoboDojo 移除提示中的桌高和接触高度，禁用单点猜高测量。双臂及腕部相机按硬件参数和关节角计算。执行期间屏蔽原生奖励提前停止。BEHAVIOR 使用相对指令推算底盘行程，遇阻时可能漂移。手臂规划不导入场景和持物网格。
- 原生测试开启 ROZ_TEST_LIBERO 和 ROZ_TEST_ROBOSUITE，使用 OSMesa。381 项中 376 项通过，5 项跳过。另在 R1 Pro 环境单独通过其中一项底盘坐标隔离测试。首次在数据盘运行时一项统计测试失败，换用内存临时目录后通过，原因未确定。
- RoboTwin 按铃场景仅维持姿态一步，终局按预期未达标。BEHAVIOR 两个 26 号实例各执行 140 步。RoboDojo 在 align_blocks 等待四步，三路录像通过解码。腕部相机旋转顺序已纠正。两次因显存和渲染设备初始化错误中断，指定物理渲染卡后通过。离线对照同一初态的三台相机和两臂末端，最大位置差小于 0.056 毫米，最大角度差小于 0.018 度。
- 上述均为接口、权限或开发验证。历史成绩对应旧配置，不能作为本轮正式重测结果。旧版复现请使用提交 38441c0 和当时的环境与摘要。

## 2026-12-24 · 收紧评测信息权限

RoboTwin 在结束后判分。LIBERO-Pro 正式评测默认禁用特权信息和任务先验。RoboDojo 共享规划器移除固定桌面，重测全部 34 题。BEHAVIOR 改用无场景地图的规划和物理夹爪，重测两项各 25 次。下方历史分数仅对应旧协议。

验证记录：374 项单元测试中 351 项通过，23 项跳过。RoboDojo 无模型检查通过，第 1 题在首次动作前多次断流并触发 360 秒等待超时，单列为中断。BEHAVIOR 汽水罐 26 号实例完成 140 步开发检查，不计入成功率。

## 2026-12-23 · BEHAVIOR 两项抓取子任务 · 49/50（98%）

[实验报告及 50 个视频](artifacts/acceptance/behavior-pickup/README.md) · [复核与重跑](scripts/behavior/reproduce/README.md)

2026-12-22 · [独立评测入口](scripts/behavior/README.md)。已核对两项任务的实例 1–26，完成离线判分、动作参数与深度投影测试。2026-12-23 在上游 Isaac Sim 6.2 适配分支中完成两题第 26 号实例各 82 步夹爪和转向检查。此前 v1 因单场景接口变化中止，v2 在线开发因 Warp 设备接口变化中断。v3 修复后两题均保存三视角视频和控制记录。两次 v3 在线开发都未抓起物体，v4 定位到规划器缺少世界缩放接口。v5 修复后，两项无模型开发检查分别执行 167 和 197 步，双臂实际关节反馈均有变化。[正式结果与复核](artifacts/acceptance/behavior-pickup/README.md) 已完成，汽水罐 25/25，收音机 24/25，50 个合成视频均已解码。已保存 50 个正式回放、控制步和[独立复核入口](scripts/behavior/reproduce/README.md)，不包含开发视频。此前三套基准保持原样。

## RoboDojo Agent Track

2026-12-22 · [复现程序](scripts/robodojo/README.md) · [本地实验报告](artifacts/acceptance/robodojo-34/README.md) · [离线回放](artifacts/acceptance/robodojo-34/index.html)。34 题均已取得有效结果，30 题成功，平均 90.00 分。发布 34 个三视角合成视频，每题一个。第 25、28 题中断后补测，使用 Isaac Sim 6 兼容环境。每题一个布局，未进行官方验证。
在原机独立目录还原仿真环境，使用 align_blocks 完成无模型四步自检和三视角录像。基于原生判分、模型用量、执行记录和视频离线复核 34 题。跨机安装与在线全量复跑待验证。

## RoboTwin 2.0 Clean

2026-12-20 · [50 题原生判定](docs/robotwin-clean-50.md) **40/50（80%）**。49 题使用 seed 2。第 30 题按初始化规则顺延至 seed 5，完成一轮后判定 FAIL。已保存全部动作和关节反馈。[复现与工程隔离](docs/dual-arm.md) · [历史版本与中断记录](docs/history/robotwin/README.md)

## LIBERO-PRO Astra

2026-12-20 · [单计划 40 题](artifacts/acceptance/libero-pro-40.md) **37/40（92.5%）**。四套件依次为 10、10、9、8 题通过。平均每题 206.94 秒、699,542 Token。使用 `reproduce.py astra` 对应的独立用量采集补丁。保留[完整双视角回放](artifacts/acceptance/libero-pro-40/replay/index.html)。本次主分支整合只核对已封存的实验数据、源码和视频文件，未重跑评测。

## 历史记录 · Roz C 多候选视觉复核

[Roz C 感知修订](https://github.com/AlvinAi96/Roz/commit/518db433da70645cecba8bff7644686f17c2274e) 于 2026-12-18 00:14（北京时间）提交，增加同帧多候选比较和换视角复核。LIBERO-PRO 40 题跨版本合并成绩为 37/40（92.5%），平均每题 371.70 秒。见[逐题结果与复现范围](artifacts/acceptance/libero-pro-40-history.md)。
