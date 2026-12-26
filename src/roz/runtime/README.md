# 运行与分支

[混合策略入口](policy/README.md)　声明命令、运行受限程序，按公开回执截断或离线回放。单臂继续使用原有宿主与程序令牌。

[自动检查](../checks/common/README.md)　预算先核对时间，再扣除预留步数。IPC 保留结构化预算事件。

**扩展入口**　新增公开操作先核对 [catalog.py](catalog.py) 和 [robot_api.py](robot_api.py) 的分发与模式限制。经受限程序、批量或直接调用时分别验证权限和计数。更新本页与[工具指南](../../../docs/tool-guides.md)。 见[扩展规范](../../../docs/extension-guide.md)。

正式评测禁止特权观测和任务先验。运行层在首次观测前设定后端权限，默认不向策略提供场景元数据。缺少权限字段时，回放文件也按受限模式处理。

一个会话持有一套仿真状态。负责接收命令、执行分段程序、计费、存档和终局封存。

默认程序预算仍为 16 段。长程评测可以显式设置 `limits.programs` 为 1 至 128，动作步数和时间预算独立计费。

## 相对放置接口

`propose_relative_placement` 可单独查询、批量查询或在受限程序中使用。输入必须是非特权 RGB-D 下的同帧主视图候选。
在线视觉模式下 `place_visible` 接收相同关系，`between` 需提供 `second_reference_id`。
直接查询不消耗动作，搬运和松爪仍通过原有预算入口。

## 视觉段状态

视觉段未请求检查时，子任务状态保留 `NOT_CHECKED`，不因该状态写入任务记忆的失败列表。
程序异常、运动诊断、原始回执和最终独立评分仍分别记录。

## 在线视觉决策

在线非特权 Coding Agent 的程序由策略代理设置 `visual_execution=true`。宿主执行动作并返回其后的当前图像，
前后条件留在提交记录中，阶段显示 `NOT_CHECKED`。需要时，Agent 在程序外单独请求诊断。
手动和固定脚本仍可使用原有宿主前后条件。原生判定由封存流程给出。

## 设计思路

宿主进程持有环境，临时程序在子进程里运行。命令锁保证同时只运行一段程序，工具锁逐次串行操作环境。每次动作先扣一步，环境返回后再确认。恢复只回退仿真和计划，累计预算与旧分支记录保留。

## 阅读顺序

从 [CLI](../cli.py) 的 host 分支进入 supervise，再沿 create → Runtime.tool → dispatch → Runtime.step 阅读。

- [host.py](host.py) 监督宿主进程和总时限。
- [factory.py](factory.py) 将配置组装成会话。
- [session.py](session.py) 处理状态变化和动作。
- [robot_api.py](robot_api.py) 按权限分发工具。
- [runner.py](runner.py) 检查条件、运行脚本、收集结果。
- [budget.py](budget.py) 管理时间、动作与程序次数。
- [checkpoint.py](checkpoint.py) 校验存档、恢复并刷新观测。

## 接口与调用

宿主内调用示例，假设 session 是已创建的开发会话。
```python
saved = session.checkpoint("接触前")
observation = session.tool("observe", {})
remaining = session.budget()["actions_remaining"]
```
需要恢复时调用 `session.restore(saved["checkpoint"], "记录失败原因")`，核对返回的 branch 和 observation_event。校验失败会禁止继续运动。

### 从失败程序重跑

启动宿主时加 `--failure-checkpoints`，或在评测清单写入 `"failure_checkpoints": true`。通过前置检查后，宿主在子进程启动前暂存仿真和传感器状态。关卡未通过的请求没有改变现场，只有实际执行但失败或未能确认结果的程序会后台写盘。计时见 `failure_checkpoint_capture.wait_s` 和 `failure_checkpoint_saved.queue_s/write_s`，快照在原运行的 `private/` 下。

```bash
roz replay-segment --source runs/original --segment 4 --run runs/debug-004
```

指定 `--request revised.json` 可替换段请求，指定 `--sam3-socket` 或 `--pyroki-socket` 可连接同一套分割与逆解服务。旧记录没有快照时可加 `--from-actions`，从官方初态重放已确认的主分支动作，遇到不明确的动作或分支则拒绝。恢复会取新观测。引用旧轨迹编号、语义候选等会话资源的程序，需要在修订版中重建这些输入。调试在独立目录运行，无需调用 Coding Agent，结果不进入原评测。

检查可声明 `role`。省略或使用 `required` 时沿用前置拦截。用 `confirm` 时，前置不通过返回补证据的决策提示。用 `diagnostic` 时仍记录检查结果，程序准入和阶段结果独立于该项。只有诊断项的后置检查继续显示未确认。

`adjust_view` 由受限程序工作进程调用，经同一会话计动作，并用新的观测编号返回短移结果。CLI 或 Agent 的直接单次查询入口只可用于读观测与规划，短动作通过已准入程序提交。

## 依赖方向

只允许环境适配器写仿真状态。运行层调用工具、记忆与记录，生成的脚本只获得受限客户端。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期恢复后场景回到第 30 步，账单为 42 步，普通轨迹不能使用回位预算。

```bash
python -m unittest discover -s tests -p 'test_session_boundaries.py' -v
```

## 会话入口与程序提交

1. [config.py](config.py) 将任务配置交给 [host.py](host.py)。父进程在启动子进程前设置渲染环境，整轮计时包括初始化。
2. [transport.py](transport.py) 创建只读网页和 [ipc.py](ipc.py) 中的 Unix 套接字。就绪后才发布 host.json 和 ROZ_SESSION，退出时监督进程也会检查残留套接字。
3. [client.py](client.py) 的 `for_run(目录).call("observe")` 和 CLI 使用同一条调用路径。每个调用有唯一编号，发送后断线保留 RESULT_UNKNOWN。不要自动重发。
4. [program.py](program.py) 读取受限程序及首行声明。[runner.py](runner.py) 检查条件，创建工作进程并发放临时令牌。脚本只能使用登记工具，不能执行新的外层命令。执行结束立即撤销令牌。

验证命令见[配置指南](../../../configs/README.md)。另运行
`python -m unittest discover -s tests -p test_ipc.py -v`，核对无效请求、重复编号、跨进程调用与中断处理。

`grasp_visible`、`place_visible` 和 `transfer_visible` 的 IPC 请求须带本次已准入程序的临时令牌。步骤沿用会话动作入口，暂停、超时、动作计费和后置条件仍按同一套规则处理。`transfer_visible` 让两段动作共用一个程序的预算并保留分别可查的抓取、放置回执。参数和阶段回执见[工具指南](../tools/README.md#闭环抓放与多候选规划)。
