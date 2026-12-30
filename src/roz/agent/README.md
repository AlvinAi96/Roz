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

四套基准的正式启动脚本从[策略配置](../../../configs/policy.json)读取模型和推理强度。单独运行 `python -m roz.benchmarks.libero.policy` 时，若未设置 `ROZ_CODEX_MODEL_CONFIG`，会沿用本机 Codex 的模型设置。每个回合使用独立的临时会话。查看回执中的 `inherited_model_config` 和 `reasoning_effort`，可以核对实际加载的配置与服务返回的推理强度。

## 排查模型收到了什么

查看 `tool_transcript`。`origin` 区分宿主首帧和模型请求，`image_channel` 标记图片的发送方式，`reply` 保存调用结果。遇到断线先核对动作记录，避免重复抓放。

## 读取模型交互记录

四套基准共用 [Policy.run](../runtime/policy/__init__.py)。新回合在模型会话返回后将脱敏记录写入 `private/interactions.json`，与 `policy-events.jsonl` 共用同一个运行目录。图片仍保存在 `policy-frames/`。

文件格式为 `roz.interactions.v1`。顶层记录基准、策略模式、模型、推理强度、预算和会话状态。`initial` 包含准备发送的任务输入 `prompt`、基础指令 `base_instructions`、开发者指令 `developer_instructions` 和工具声明 `dynamic_tools`。`events` 按发生顺序排列，`at` 是距会话开始的秒数。

| 事件 | 怎样使用 |
|---|---|
| `request` | `origin=host` 是首帧请求。`origin=model` 是模型输出，`arguments` 包含命令和参数，程序源码在 `payload.code` |
| `feedback` | 按 `request` 配对。`text` 是交给客户端的文本，`images` 按发送顺序列出图片文件名。`channel=turn/start` 表示随任务发送的首帧。后续程序只附最近一组有图的反馈 |
| `message` | 模型对外输出的文字 |
| `usage` | 模型服务上报的用量，`last` 为最近一次，`total` 为累计值。不要把多条累计值相加 |
| `compaction` | 客户端报告发生了上下文压缩，只保存发生时间 |

将 `RUN` 指向单个回合的目录。以下命令只读本地文件，按顺序列出模型选择的命令和对应的图片数量。

```bash
# 按请求编号关联模型输出和工具反馈，缺少反馈时保留未知状态。
python - "$RUN" <<'PY'
import json, sys
from pathlib import Path

run = Path(sys.argv[1])
data = json.loads((run / "private/interactions.json").read_text())
events = data["events"]
feedback = {e["request"]: e for e in events if e["kind"] == "feedback"}
for event in events:
    if event["kind"] == "request" and event["origin"] == "model":
        number = event["request"]
        result = feedback.get(number)
        args = event["arguments"]
        command = args.get("command") if isinstance(args, dict) else "无效请求"
        print(number, command, len(result["images"]) if result else "未确认发送")
PY
```

整理训练样本时，保留任务、首帧和此前已发送的反馈，将下一条 `origin=model` 的请求作为输出。该请求执行后的截图和结果只能用于后续交互。排除独立评分和未发送的中间画面。多条请求共用一次用量更新时，无法确认后一个决策是否已收到前一条反馈，请单独核对。

记录覆盖 Roz 与 Codex 客户端之间的可见交互。服务内部的完整推理上下文和隐式思考不可见。旧回合、进程被强制终止或文件写入失败时，可能没有这份记录。请按[原始回执](../../../docs/architecture.md#在哪里查看-codex-会话记录)核对已有内容，不补写缺失的历史输入。记录和图片只留在本地，分享或训练前请复查敏感信息。
