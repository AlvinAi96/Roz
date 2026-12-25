# 操作一个已启动的会话

从[首页](../README.md)启动终端 A。命令的 `--run` 指向运行目录，或者把启动时显示的 session 路径设为 `ROZ_SESSION`。同一台机器上的命令行、Python 和组合程序共用同一个环境。

## 查看与执行

```bash
roz context --run runs/first-session
roz observe --run runs/first-session
roz exec examples/first_step.py --run runs/first-session
```

`context` 返回计划、最近四段反馈、有效事实和预算。支持相机时可加 `--camera robot0_eye_in_hand`。观测中的 obs_id、标定与 RGB-D 文件指向同一时刻。图像坐标从左上角开始，深度是沿相机光轴的米数。轻量桌面环境只提供状态与预览。

以下 Python 代码在本机终端运行，需要已有会话。

```python
from roz.runtime.client import for_run

client = for_run("runs/first-session")
state = client.call("observe")
print(state["observation"]["steps"])
print(client.call("context")["budget"])
```

设置环境变量后可直接使用 `Client()`。命令和脚本会改变同一个环境。执行下一步前检查预算和最新观测。

## 组合脚本

受限脚本由宿主提供工具函数。不要导入模块、调用 print 或读文件，给 `result` 赋值即可返回结果。脚本的局部变量不会保留到下一段。[示例](../examples/first_step.py)首行的 `# roz` 后面可以附一行 JSON。

| 字段 | 用途 |
|---|---|
| id、goal | 阶段编号和目标。新编号会加入计划 |
| estimated_actions、timeout_s | 启动前的预计动作数和最长执行时间。实际每步仍受总预算约束 |
| preconditions | 所有前置条件返回 PASS 才启动脚本 |
| postconditions | 宿主在脚本结束后检查。省略则子任务保留 NOT_CHECKED |

需要先规划多段时，使用 `roz plan --run 运行目录 --file plan.json`。文件是由 id、goal 对象组成的数组。
`roz execute --run 运行目录 --file segment.json` 接收完整的单段声明，含 code 和至少一项后置条件。

## 工具与证据

| 目标 | 入口和限制 |
|---|---|
| 取图、测量 | `capture`、`measure_region`、`measure_color`。用当前 capture_id 选择可见区域。RGB 模式可用 `triangulate` 估计对应特征点 |
| 移动 | `step` 按观测中的 action_dim、action_bounds 和 control_spec 传入动作。夹爪指令不能证明抓稳 |
| 规划 | `solve_ik`、`propose_grasps`、`plan_joint_path`、`execute_joint_path`。仅关节控制配置支持关节跟踪。运动后重新取图 |
| 检查 | `check` 接收 predicate。末端到位、轨迹完成和视觉随动各自有独立判定。遮挡或过期时不能推断成功 |
| 记忆 | `remember` 需要本次运行的证据编号，运动后位置事实过期。跨任务经验默认关闭 |
| 学习控制器 | [已登记的策略](learned-policies.md)按其输入范围和步数上限执行 |

详见[工具分发](../src/roz/runtime/robot_api.py)和[条件检查](../src/roz/tools/verification/common/checks.py)。开发模式中可用 `client.call("checkpoint", label="接触前")` 存档，再用 `client.call("restore", checkpoint=编号, reflection="说明失败原因")` 恢复。新分支重新取图，所有开销保留。

## 断线与停止

Unix 套接字收发单行 JSON。请求包含 call_id、tool、args，响应包含同一编号、ok 和 result 或 error。
`Client.call` 返回结果，失败抛出 SessionError。需要完整回执时使用 `client.request("observe", {})`。

| 错误 | 处理 |
|---|---|
| SESSION_UNAVAILABLE | 未连接，核对运行目录和宿主状态 |
| INVALID_ARGUMENT | 核对字段、类型、当前权限和阶段 |
| RESULT_UNKNOWN | 已开始发送但未收到有效响应。先按 call_id 查记录和当前状态，避免重复动作 |
| DUPLICATE_CALL | 编号已经使用，宿主拒绝重复执行 |
| SESSION_BUSY | 另一个命令仍在执行。停止操作可独立发出 |

`roz stop` 请求取消当前程序或动作。原生调用返回后才可在下一步前停止。
`roz finish` 封存并结束手动会话。原生判定只在宿主结束后公开。
[评测](evaluation.md)不允许在已启动用例上静默重试。

### 按文字描述测量

启用分割服务后，用 `roz observe` 的 obs_id 调用
`roz measure --obs-id 观测编号 --target "blue cup" --run 运行目录`。
返回所有匹配候选，三维可用性以每个候选的 quality.usable_3d 为准。
[测量原理与 Python 示例](../src/roz/tools/README.md#同一帧测量多个目标)。
