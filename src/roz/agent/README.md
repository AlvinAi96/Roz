# Coding Agent 接口

组织可见上下文，向在线模型提供受控的机器人命令。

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

对一个物体、一个目的地且两者可见的抓放，Agent 依据任务原句选择目标、目的地和关系，可把同一个 `place_check` 目标交给调用 `transfer_visible` 的一个程序。空爪和视角准备可随场景安排。涉及多物体、遮挡后的重新定位或必须先满足的条件时，按这些依赖拆段，再用 `grasp_visible`、`place_visible` 或其他工具。工具传回停止环节和证据，供 Agent 只调整受影响的阶段。见[闭环抓放与多候选规划](../tools/README.md#闭环抓放与多候选规划)。

短距补拍调用 `adjust_view`，同一程序可依据新观测编号核对摆放条件或继续原已选目标。普通抓放继续使用 `transfer_visible`，其中放置阶段遇到口沿视野不足会尝试局部续接。只有失去当前实体证据或耗尽局部预算才提交新程序判断。扰动现场或更换目标时重新核对计划。

已确认最后一件时，在 `place_visible` 或 `transfer_visible` 传入 `withdraw_after_release=False`。松爪后仍需核对当前的两次实际画面并封存相同的终局判定。

## 依赖方向

模型端只能经客户端操作任务，不能自行访问模拟器或检查点文件。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。测试使用协议样本，预期拒绝越界工具，不调用在线模型。

```bash
python -m unittest discover -s tests -p 'test_codex_policy.py' -v
```

## 启动前的检查

[skill.py](skill.py) 从项目或安装包读取通用[操作说明](../../../.agents/skills/robot-use/SKILL.md)。
模型只收到该说明、工具签名、任务原句和当前上下文。对照说明和本机其他技能不在输入中。
`run.json` 的 source_manifest 含操作说明摘要。查看[配置示例](../../../configs/README.md)了解如何区分手动与在线模式。
