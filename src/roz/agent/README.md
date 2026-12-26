# 模型通信

## 模块职责

把任务原句、相机图像和允许展示的状态发给模型，再把模型的请求交给[统一入口 Policy](../runtime/policy/README.md)。这里不依赖机器人有几条手臂。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`provider.py`](provider.py) | 四套基准共用。连接模型、发送图片、接收调用，记录用量、耗时和断线原因。 |
| [`context.py`](context.py) | 为本机会话整理计划、剩余预算和最近四段执行记录，标出上次观测是否有效。 |

## 跟一次取图

1. [Policy.run](../runtime/policy/__init__.py) 启动会话。宿主先执行 `observe`，把首帧和任务原句一起发给模型。
2. 模型调用 `robot`。`Policy.handle` 核对命令与参数，[当前基准](../benchmarks/README.md)负责执行。
3. 有新图时，客户端把图片和对应回执一起发出。确认它们属于当前回合后，再处理下一次请求。

## 评测使用哪个模型

[策略配置](../../../configs/policy.json)决定模型和推理强度。每个回合都使用独立的临时会话。查看回执中的 `inherited_model_config` 和 `reasoning_effort`，可以核对实际加载的配置与服务返回的推理强度。

## 排查模型收到了什么

查看 `tool_transcript`。`origin` 区分宿主首帧和模型请求，`image_channel` 标记图片的发送方式，`reply` 保存调用结果。遇到断线先核对动作记录，避免重复抓放。

[通信测试](../../../tests/agent/test_codex_policy.py) · [可接入信息](../../../docs/development/information-access.md) · [源码导航](../README.md)
