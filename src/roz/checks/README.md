# 自动检查清单

先读[编写规范](../../../docs/development/check-standard.md)，再查[公共规则](common/README.md)和下方基准入口。从仓库根目录执行 `PYTHONPATH=src python -m roz.checks --write` 更新本页，请勿手改。

[schema.py](schema.py) 定义事件和可见字段。[registry.py](registry.py) 校验适配器声明的输入源、规则和 tools.json。下表来自每个适配器默认启用的操作及其检查声明。模型收到非暂停事件的 code、action、next 及表中附加字段。暂停事件仅交宿主。

| 事件 | 触发阶段与对象 | 输入 | 判据 | 当前处置 | 任务处置 | 模型附加字段 |
|---|---|---|---|---|---|---|
| ACCESS_DENIED | 请求前 · 操作白名单 | allowed, requested | 请求未获本会话授权 | REJECT_REQUEST | 不阻塞任务 | available |
| ACCESS_CONFIG_CONFLICT | 启动 · 权限与配置 | authorization | 评测权限冲突或必需检查不可用 | BLOCK_START | 立即暂停任务 | 无 |
| REQUEST_TOO_LONG | 动作前 · 可计步的整段请求 | steps, remaining, reserve | 请求步数大于扣除预留的可用步数 | REJECT_REQUEST | 不阻塞任务 | available_steps |
| DEADLINE_REACHED | 请求和派发前 · 回合时钟 | seconds_remaining | 剩余时间小于或等于零 | PAUSE_TASK | 立即暂停任务 | 无 |
| STREAM_LOST | 模型收发 · 在线会话 | terminal_received, call_id, receipt | 未收到回合终态时连接关闭 | PAUSE_TASK | 立即暂停任务 | 无 |
| OBSERVE_FIRST | 请求前 · robot.program | has_observation, program | 没有观测时请求非空操作 | REJECT_REQUEST | 不阻塞任务 | 无 |
| NOT_CHECKED | 程序内 · 视觉诊断 | visual_execution, requested | 视觉程序请求独立诊断 | SKIP_DIAGNOSTIC | 不阻塞任务 | 无 |
| SCENE_MISMATCH | 首次启动 · 场景守卫 | index, seed, envs, count, seeds, layout | 非单次执行、种子或布局不符 | BLOCK_START | 立即暂停任务 | 无 |
| TRACKING_ERROR | 每个路点后 · 双臂运动 | arm, error_mm, error_deg, executed_steps | 任一臂误差超过 35 mm 或 20° | STOP_SEGMENT | 不阻塞任务 | arm, error_mm, error_deg, executed_steps |

## [behavior](../benchmarks/behavior/checks/README.md)

模型入口 `robot`。默认自动检查 ACCESS_DENIED、ACCESS_CONFIG_CONFLICT、DEADLINE_REACHED、STREAM_LOST、OBSERVE_FIRST。

可选独立诊断 无。

- perception/common　observe, pixels, box
- action/multi　left, right
- action/common　base, torso

## [libero](../benchmarks/libero/checks/README.md)

模型入口 `robot`。默认自动检查 ACCESS_DENIED、ACCESS_CONFIG_CONFLICT、REQUEST_TOO_LONG、DEADLINE_REACHED、STREAM_LOST、NOT_CHECKED。

可选独立诊断 check、check_collision、check_grasp、check_place。

- perception/common　observe, capture, measure, measure_color, measure_region, triangulate, inspect_candidate, select_target, basket_opening, propose_contact_alignment
- planning/single　solve_ik, plan_motion, plan_candidates, plan_joint_path, prepare_grasp, grasp_candidates, propose_grasps, placement_candidates, propose_relative_placement
- verification/common　check, verify_target, check_grasp, check_place, check_collision
- action/single　step, gripper, execute_joint_path, grasp_visible, place_visible, transfer_visible, adjust_view, translate_visible, go_home
- session/common　task_context, remember, stop_action

## [robodojo](../benchmarks/robodojo/checks/README.md)

模型入口 `robot`。默认自动检查 ACCESS_DENIED、ACCESS_CONFIG_CONFLICT、REQUEST_TOO_LONG、DEADLINE_REACHED、STREAM_LOST、SCENE_MISMATCH。

可选独立诊断 无。

- perception/common　observe, measure
- action/multi　left, right, left_grip, right_grip, hold

## [robotwin](../benchmarks/robotwin/checks/README.md)

模型入口 `robot`。默认自动检查 ACCESS_DENIED、ACCESS_CONFIG_CONFLICT、REQUEST_TOO_LONG、DEADLINE_REACHED、STREAM_LOST、TRACKING_ERROR。

可选独立诊断 无。

- perception/common　look, measure, inspect
- planning/multi　preview
- action/multi　move, release, open, shift, place, trial, carry, deposit
- verification/common　compare, alignment
- session/common　finish
