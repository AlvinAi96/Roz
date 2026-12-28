# 本地会话接口

这里介绍怎么在命令行手动发请求。要跟踪模型在四套评测中发出的 `robot` 请求，请看[请求执行流程](../architecture.md#宿主怎样执行请求)。

先按[桌面示例](../../examples/README.md#1-先跑一步)用 [`tabletop.yaml`](../../configs/examples/tabletop.yaml) 启动本地会话。在另一个终端操作同一个运行目录。

```bash
roz context --run runs/first
roz observe --run runs/first
roz exec examples/first_step.py --run runs/first
```

`context` 返回计划、最近反馈和预算。`observe` 返回当前状态。`exec` 执行一个[受限程序](../../examples/first_step.py)。

## 从 Python 调用

```python
from roz.runtime.client import for_run

client = for_run("runs/first")
print(client.call("observe")["observation"]["steps"])
print(client.call("context")["budget"])
```

## 写一段程序

首行可用 `# roz` 加单行 JSON 声明阶段。宿主提供工具函数，脚本给 `result` 赋值返回结果。禁止导入模块、访问文件或直接读取环境。变量只在当前段内有效。

| 字段 | 含义 |
|---|---|
| `id`、`goal` | 阶段编号和目标 |
| `estimated_actions`、`timeout_s` | 预计动作数和超时。每一步仍按实际执行扣减 |
| `preconditions` | 全部通过才执行 |
| `postconditions` | 执行后核对。省略时子任务为 NOT_CHECKED |

要预先安排多段，使用 `roz plan --run runs/first --file plan.json`。文件为 `id`、`goal` 对象组成的数组。`roz execute` 接受含 `code` 与后置条件的单段 JSON。

## 判断结果

| 看到什么 | 如何处理 |
|---|---|
| 程序 PASS | 查子任务证据。执行完程序不代表完成任务 |
| 证据 UNKNOWN | 检查遮挡、时序和传感器，再决定是否补拍 |
| 部分执行或超时 | 先读实际步数和最近记录。不得盲目重发 |
| 已封存 | 用 `roz report` 或 [回放](replay.md)核对终局，不再下发动作 |

[工具指南](tool-guides.md) · [运行层](../../src/roz/runtime/README.md) · [混合策略](../development/policy-standard.md)
