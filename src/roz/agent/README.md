# 模型与机器人的通信

## 模块职责

任务开始时，`agent` 把任务指令和相机画面发给模型。模型选好工具后，它把请求交给当前基准的[适配器](../benchmarks/README.md)，再把执行结果和新画面发回模型。具体动作由[工具](../tools/README.md)执行。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [provider.py](provider.py) | 四套基准共用。启动模型会话，收发图片和工具请求，记录调用耗时、会话用量和中断原因。 |
| [codex.py](codex.py) | 启动 LIBERO 单臂任务。告诉模型本次能用哪些工具，检查请求，再交给机器人执行。 |
| [context.py](context.py) | 整理单臂任务的指令、计划、最近四段执行记录和剩余预算，标出上一次观测是否仍有效。 |
| [queries.py](queries.py) | 整理单臂工具的返回结果。允许模型一次查询最多 6 项，例如对比几个候选物体。批量查询不能移动机器人。 |

## 跟一次调用

以 LIBERO 中“选中桌上的杯子”为例。

1. [`codex.run`](codex.py) 读取任务和可用工具。[`ProductClient.run`](provider.py) 先请求一次 `observe`，把第一张图和任务一起发给模型。
2. 模型要求测量杯子时，[`RobotBroker.handle`](codex.py) 检查 `measure` 是否开放。获准后，[运行时](../runtime/README.md) 调用工具，返回候选编号和位置。
3. 模型根据结果决定要再看一眼、比较候选，还是执行抓取。一次请求可以包含多步动作，详见[调用方式](../../../docs/development/policy-standard.md)。

## 排查一次调用

打开运行记录里的 `tool_transcript`，按顺序看三项。

- `origin` 表示谁发起了请求。`host` 是程序主动取首帧，`model` 是模型选择的调用。
- `image_channel` 表示图片从哪里发出。首帧用 `turn/start`，后续图片用 `turn/steer`。纯文字回复没有这个字段。
- `reply` 记录工具执行结果。断线后先看已完成了哪些动作，避免重复执行。

[模型与权限测试](../../../tests/agent/README.md) · [允许传给模型的信息](../../../docs/development/information-access.md) · [源码导航](../README.md)
