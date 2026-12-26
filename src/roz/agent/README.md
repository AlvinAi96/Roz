# Coding Agent 接口

[模式和回放](../../../docs/policy-standard.md)　ProductClient 统一记录逐次用量与最终累计快照。中断快照单列。

LIBERO-PRO 的初始 context 随任务发送。模型侧展示见 [queries.py](queries.py) 的 observation_for_model。相同标定和动作后状态只保留一份并给出 same_as，完整回执供审计。自定义输出、状态差异、停止原因和预算均保留。修改后用 tests/test_hybrid.py 比较展示和原记录。

[自动检查](../checks/common/README.md)　模型断流和超时仅在宿主留证，禁止自动重放。越权请求只返回当前可用操作。

[本基准注册与技能](../benchmarks/libero_pro/README.md) · [信息接入检查](../../../docs/information-access.md)

**扩展入口**　改模型可见能力先对照 [codex.py](codex.py) 的 RobotBroker.handle 和单臂适配器的 model_tool、SDK。策略加载看 [skill.py](skill.py)。同步检查首轮示例和运行层实际可调范围，避免只改提示词。 见[扩展规范](../../../docs/extension-guide.md)。

组织可见上下文，向在线模型提供受控的机器人命令。

在 [provider.py](provider.py) 的 ProductClient 中，工具结果成功写入客户端后记录 `tool_transcript[].delivery`。images 为实际内联图片张数，text_bytes 为文本的 UTF-8 字节数。字段缺失按未知处理。模型用量以逐请求回执为准，图片数和字节数无法换算成准确的 Token。

## 相对位置指令

先根据指令主视图选择持物和参照物，用同一张当前图测量。查询
`propose_relative_placement(reference_id, candidate_id, relation)` 后若选择自动规划，程序用
`result = place_visible(target_id, candidate_id, reference_id, relation)`。注意参照和持物编号在两个接口中的顺序。
若希望改用其他落点，可据候选单独规划。松爪后看新图判断，未指定的精确距离保留不确定性。

## 单次任务内的视觉规划

先用本轮原图选取像素，再批量提交 `prepare_grasp` 和目的地测量。沿用当前回合的编号，
在试抬后根据返回画面决定续接。原始轨迹留在宿主，模型默认只收到轨迹编号、端点和诊断。
冷启动评测需保持 `task_prior=false` 且不加载历史经验、外部技能或策略。
开发用失败快照只供宿主重建现场，完整评测重新初始化独立会话。

## 设计思路

每个任务使用独立模型会话。工具请求经 RobotBroker 转发，宿主裁剪观测与权限。最近四段反馈进入上下文，原生终局评分留在宿主。模型调用会消耗额度。

在线模型异常时，保留已提交的工具回执。服务商提供已知错误码时同时记录错误码和可用的 HTTP 状态。缺失时仍按异常终止处理。宿主封存后的原生判定独立保存。

完整模型记录先写入运行目录的私有归档，再上报模型用量。超过本机通信上限的回执用归档路径、摘要和计数引用，保留服务商用量与终态。完整工具记录仍可在本机核对。

每次工具请求在归档里记录宿主处理、发送回执及距上次回执的间隔。间隔包含模型服务、传输和调度等时间，用于和实际工具运行分开核对。

会话内未开放的机器人子工具、未声明的命令和格式错误会收到 `INVALID_ARGUMENT`。该请求不进入宿主，Agent 可以用剩余预算修正后继续。机器人接口以外的工具调用仍按协议违规处理。

## 阅读顺序

先看 build_context 的返回字段，再从 RobotBroker.handle 跟到 [客户端](../runtime/client.py)。

- [context.py](context.py) 从会话组织计划、观测、失败和预算信息。
- [codex.py](codex.py) 声明机器人工具并处理请求。
- [queries.py](queries.py) 把至多 6 项参数已确定的查询放入一次模型往返，仍逐项走宿主工具入口。
- [provider.py](provider.py) 启动模型客户端，核对请求和用量回执。

## 接口与调用

`session.context()` 调用 `build_context(session)`，其中 last_observation.current 表示最后一次观测在当前分支是否仍有效。在线策略通过 `run(root, codex="codex")` 连接已就绪的运行目录。

任务规划通过 `plan` 的阶段字段提交，Python 程序通过 `execute.segment.code` 提交。中途直接调用工具，宿主保存阶段和动作证据。封存后在线模型用一行 JSON 返回 `status` 和可取得的 `evidence_event`，需要解释停止时增加一条简短的 `reason`。

冻结评测会给 `run()` 传入运行所用的 `model_config`。`ProductClient` 在创建临时配置时使用该模型，通过 `thread/start` 确认服务返回的模型及已声明推理强度，再提交首条推理请求。模型调用回执中会保留服务返回的推理强度。

开发会话恢复后，`recent_failures` 的恢复条目包含 Agent 的 `reflection` 和宿主的历史视觉 `checks`。核对其中的 `evidence_event`，用新分支的观测决定下一段动作。

选择相似候选时，Agent 可用 `inspect_candidate(candidate_id)` 按需接收该候选的原始 RGB 局部图。回执记录图片摘要、原图坐标、相机和观测编号。工具只返回当前会话的图像证据。

若已选出同一帧中的两个候选，可用 `robot(command="batch", payload={"calls":[{"name":"inspect_candidate","arguments":{"candidate_id":"候选 A"}},{"name":"inspect_candidate","arguments":{"candidate_id":"候选 B"}}]})` 一次比较。按顺序读 `results`，其中 `ok` 表示子请求是否返回，`result.status` 给出工具结论，`inline_image_index` 对应附图。批内逐项处理，编号依赖前一调用结果时须分开提交。动作、阶段提交、恢复与封存走各自入口。

直接规划和批量规划均由 `result_for_model()` 精简模型回执。通过后可用 `plan_id` 在程序中执行原路径，也可查看 `waypoint_count`、`start_joints`、`goal_joints` 和碰撞诊断。自定义程序确实需要逐点数据时，可在规划查询的 `arguments` 加 `"include_waypoints": true`。需要复盘时，从宿主工具记录读取完整路径和持物表面采样。

在线非特权 Coding Agent 默认采用视觉决策。宿主返回程序结果和动作后的 RGB 图像。
Agent 依据画面决定是否从程序外查询 `check_collision(plan_id=…)`、`check_grasp` 或 `check_place`。
可用 `plan_candidates` 按视觉优先级在宿主筛选位姿，同帧同参数测量复用已有证据编号。

对一个物体、一个目的地且两者可见的抓放，可提交调用 `transfer_visible` 的一个程序。程序移动和松爪后看回执画面。
也可用 `plan_motion`、`execute` 和 `gripper` 执行已确定的位姿。
最后一件可用 `withdraw_after_release=False` 原地松爪，然后根据画面决定封存。

## 依赖方向

模型端只能经客户端操作任务，不能自行访问模拟器或检查点文件。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。测试使用协议样本，预期拒绝越界工具，不调用在线模型。

```bash
python -m unittest discover -s tests -p 'test_codex_policy.py' -v
```

## 启动前的检查

[skill.py](skill.py) 从项目或安装包读取通用[操作说明](../../../.agents/skills/robot-use/SKILL.md)。
首轮输入组合主说明、当前基准适用的补充策略、获准的操作清单、接口用法、任务原句和当前上下文。对照说明和本机其他技能不在输入中。
`run.json` 的 source_manifest 含操作说明摘要。查看[配置示例](../../../configs/README.md)了解如何区分手动与在线模式。

### 包装相似时对照候选

在同一帧用中性类别词调用 `measure`，再提交 `robot(command="compare_candidates", payload={"candidate_ids":["候选 A","候选 B"]})`。这是 Agent 侧的只读快捷命令。它按顺序复用已有的 `inspect_candidate`，每次接受 2 到 6 个不同编号。单项失败时保留该项回执，仅有图的条目带从 1 开始的 `inline_image_index`。调用方应检查各项的观测编号与相机再比较。

模型结合全景和局部图判断包装、文字和形状，在 `select_target` 的 `basis` 中说明依据。图像模糊时可重新取证。分割分数只表示检测置信度。命令不代选、不执行动作，也不要求清晰的单一目标增加一次调用。见 `tests/test_codex_policy.py` 中的缺图与编号测试。

### 评测宿主取消等待

RoboDojo 的策略线程可给 ProductClient 设置 cancel_event。read 在读取消息前检查该事件，阻塞轮询间隔至多 0.5 秒。取消后由原线程发出中断并保留已接收的用量。其他未设置此事件的客户端沿用原有时限。取消本身不代表模型服务已确认停止。

策略会话由 `provider.clean_profile` 生成独立配置。用户在 Codex 的 `[features]` 中显式启用 `respect_system_proxy = true` 时，新会话也启用该开关，包括固定模型的评测。其他功能开关仍按隔离规则处理。实际网络路径需另行验证。
