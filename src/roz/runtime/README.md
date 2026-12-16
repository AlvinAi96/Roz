# 运行与分支

一个会话持有一套仿真状态。负责接收命令、执行分段程序、计费、存档和终局封存。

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
