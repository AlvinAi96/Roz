# 运行记录

## 模块职责

要查“模型要求夹爪移动几步，机器人实际走了几步”，从这里读。使用 [Runtime](../runtime/session.py) 的回合把事件写入 `run.sqlite`，也可逐行读 `events.jsonl`。批次中的一题位于 `cases/<编号>/run/`。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`store.py`](store.py) | 把事件、图像和程序输出写到本次运行目录，并登记文件位置。 |
| [`database.py`](database.py) | 创建和查询 SQLite 数据库，按事件、调用和执行分支关联记录。 |
| [`execution.py`](execution.py) | 从可公开的事件中还原计划、程序检查及实际执行顺序，供回放页使用。 |
| [`accounting.py`](accounting.py) | 按调用编号去重，汇总动作数、模型用量和费用，保留未知值。 |
| [`redaction.py`](redaction.py) | 识别嵌套凭据字段及文本中的认证头、密钥和带凭据的网址，返回脱敏副本。 |
| [`pricing.py`](pricing.py) | 按每次模型请求的输入、缓存和输出 Token 估算等效 API 费用。 |
| [`provenance.py`](provenance.py) | 记录源码、随项目交付的配置和模型指引的摘要，跳过同目录内的个人配置。 |
| [`terminal.py`](terminal.py) | 回合结束后读取独立评分结果，生成终局摘要。 |

## 查一次抓取

| 要看什么 | 运行目录内的位置 |
|---|---|
| 四套基准的初始输入、模型请求、反馈与用量 | [`private/interactions.json`](../agent/README.md#读取模型交互记录)，图片按文件名引用同级运行目录里的 `policy-frames/` |
| 模型拿到的内容、工具请求和用量 | `artifacts/model_calls/` |
| 原图、标定和测量 | `artifacts/sensing/` |
| 规划结果和预览图 | `artifacts/planning/`、`artifacts/frames/` |
| 固定程序段、输出和报错 | `artifacts/segments/` |
| 在线短程序、逐项操作和回执 | `policy-events.jsonl` 和各基准模型回执中的 `tool_transcript` |
| 恢复状态和评分依据，仅运行程序可读 | `checkpoints/`、`private/` |

先找请求，再看下发记录和实测反馈。若断线前发出了请求，之后没有反馈，执行结果记为未知。估价和实付分开记录。

`roz report` 的 `failed_programs` 统计固定程序段。核对在线 `execute` 的异常次数时，用[离线复核脚本](../../../scripts/review/README.md)另算，保留原始报告和终局判定。

## 共享记录前

模型请求、响应和错误先脱敏，再计算摘要并写入归档。事件导出和 SQLite 使用同一份记录。四套基准的[策略入口](../runtime/policy/__init__.py)也会处理策略日志和会话结束后的模型回执。

例如，服务把请求头中的令牌原样放进错误消息时，同一条记录里能识别的令牌及其回显都会显示为 `[REDACTED]`。匹配值只在处理这条记录时使用。Token 用量和费用照常统计。

无明显特征的字符串可能无法识别。不要把凭据写入任务指令或程序。程序源码、仿真快照、原始进程输出、图像和录像可能保留原文，分享前须单独核对。旧运行目录不会被自动改写。见[脱敏测试](../../../tests/runtime/test_redaction.py)。
