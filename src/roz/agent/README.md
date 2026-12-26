# 模型与机器人的通信

## 模块职责

四套基准都使用 `ProductClient` 把指令和相机画面发给模型。模型提出工具请求后，客户端把请求转交给当前基准，收到执行结果后再发回模型。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`provider.py`](provider.py) | 四套基准共用。启动模型会话，收发图片和工具请求，记录调用耗时、用量和中断原因。 |
| [`context.py`](context.py) | 为使用 [Runtime](../runtime/session.py) 的会话整理指令、计划、最近四段执行记录和预算，标出上次观测是否仍有效。 |
| [`codex.py`](codex.py) | 启动 LIBERO-PRO 的模型会话，声明可用工具，检查并转交模型发来的请求。 |
| [`queries.py`](queries.py) | 整理 LIBERO-PRO 的观测和工具结果。支持一次比较最多 6 项只读查询。 |

## 跟一次调用

四套基准都先取得首帧，再由模型决定是继续观察、调用工具，还是执行[多步程序](../../../docs/development/policy-standard.md)。具体请求从这里进入。

| 基准 | 请求交给谁 |
|---|---|
| [LIBERO-PRO](codex.py) | `RobotBroker.handle` 检查命令，再交给[运行时](../runtime/README.md)。 |
| [RoboTwin](../../../scripts/robotwin/run.py) | [Episode.handle](../benchmarks/robotwin/episode.py) 处理头部相机与双臂动作。 |
| [RoboDojo](../benchmarks/robodojo/joint/planner.py) | `Planner` 等待三路相机和双臂反馈，再处理下一段。 |
| [BEHAVIOR](../../../scripts/behavior/episode.py) | [Bridge.handle](../benchmarks/behavior/bridge.py) 接收底盘、躯干或手臂请求。 |

## 排查一次调用

按顺序查看运行记录 `tool_transcript` 里的三个字段。

- `origin` 表示谁发起了请求。`host` 是程序主动取首帧，`model` 是模型选择的调用。
- `image_channel` 表示图片从哪里发出。首帧用 `turn/start`，后续图片用 `turn/steer`。纯文字回复没有这个字段。
- `reply` 记录工具执行结果。断线后先看已完成了哪些动作，避免重复执行。

后续图片和同一次操作的状态一起发送。程序确认图片属于当前回合后，才处理下一条请求。

[模型通信测试](../../../tests/agent/test_codex_policy.py) · [模型可用信息](../../../docs/development/information-access.md) · [源码导航](../README.md)
