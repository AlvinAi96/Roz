# LIBERO-PRO 视觉程序内的检查

[注册与权限](../README.md) · [判据](coverage.py) · [现场入口](../../../runtime/robot_api.py)

RobotBroker 给非特权在线程序标记 visual_execution。dispatch 先校验操作名，再检查执行模式。控制器无需等模型提出安全请求。

| 调用 | 预期 |
|---|---|
| 程序外调用已获授权的 check_grasp | 正常进入诊断，按观测证据返回，不能推定抓稳 |
| 视觉程序内调用 check、check_grasp、check_place 或 check_collision | 跳过该诊断，原 status 为 NOT_CHECKED，incident.action 为 SKIP_DIAGNOSTIC，继续程序 |
| 模式缺失或无效 | 拒绝处理，不假定程序外模式 |

程序结束后先查看新图，再按需要调用可用诊断。这里的 NOT_CHECKED 表示本次没有检查，不能作为成功证据。verify_target 沿用自己的证据约定。

新增受限诊断时维护 DIAGNOSTICS、工具目录、适配器和权限测试。整段执行前由 runner 校验 estimated_actions，动作下发前由运行层复核预算。验证 test_checks.py、test_ipc.py 和 test_session_boundaries.py。
