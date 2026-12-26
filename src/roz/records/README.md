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
| [`pricing.py`](pricing.py) | 按每次模型请求的输入、缓存和输出 Token 估算等效 API 费用。 |
| [`provenance.py`](provenance.py) | 记录当次使用的源码、配置和模型指引，供复现时比对。 |
| [`terminal.py`](terminal.py) | 回合结束后读取独立评分结果，生成终局摘要。 |

## 查一次抓取

| 要看什么 | 运行目录内的位置 |
|---|---|
| 模型拿到的内容、工具请求和用量 | `artifacts/model_calls/` |
| 原图、标定和测量 | `artifacts/sensing/` |
| 规划结果和预览图 | `artifacts/planning/`、`artifacts/frames/` |
| 程序、输出和报错 | `artifacts/segments/` |
| 恢复状态和评分依据，仅运行程序可读 | `checkpoints/`、`private/` |

先找请求，再看下发记录和实测反馈。若断线前发出了请求，之后没有反馈，执行结果记为未知。估价和实付分开记录。

[本地回放](../web/README.md) · [批次报告](../eval/README.md) · [可用信息](../../../docs/development/information-access.md)
