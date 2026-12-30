# 模型请求与本地会话接口

## 四套基准如何接收模型请求

LIBERO-PRO、RoboTwin、RoboDojo 和 BEHAVIOR 都向模型提供 `robot` 工具。`command` 指定这次要做什么，`payload` 提供具体参数。各基准的[适配器](../../src/roz/benchmarks/README.md)把操作交给对应的机器人控制器。

例如，闭合夹爪都用 `command="tool"`。LIBERO-PRO 的 Panda 只有一个夹爪，BEHAVIOR 的 R1 Pro 还需要指定左手或右手。

| 实际请求 | `payload` |
|---|---|
| [LIBERO-PRO 第 007 题](../benchmarks/libero.md#逐题结果)闭合夹爪 | `{"op":"gripper","command":"close"}` |
| [BEHAVIOR 第 001 题](../architecture.md#第-16-次请求为什么用了-40-步)闭合左夹爪 | `{"left":0}` |

默认混合模式下，模型可以使用以下命令。

| `command` | 用途 |
|---|---|
| `observe` | 获取当前观测。宿主也用它取得首帧 |
| `plan` | 用 `stages` 记录或调整任务阶段 |
| `tool` | 执行一次操作，读取结果和可用画面 |
| `batch` | 用 `calls` 合并一组只读查询 |
| `execute` | 提交目标 `goal` 和短程序 `code`，程序用 `call` 逐项调用工具 |
| `finish` | 请求结束任务，由宿主独立判分 |

用 `roz config robotwin` 查看 RoboTwin 开放的工具，换成其他基准名即可查对应配置。要看模型实际提交了什么，打开请求回放。请求如何执行见[技术导读](../architecture.md#宿主怎样执行请求)。

## 如何手动操作本地会话

`roz observe`、`roz exec` 和下面的 Python 客户端用于桌面示例、Robosuite 和 LIBERO-PRO。双臂和移动双臂任务从[各基准脚本](../../scripts/README.md)启动。

按[桌面示例](../../examples/README.md#1-先跑一步)在终端 A 启动会话并保持运行。终端 B 在仓库根目录执行以下命令，两边的 `--run` 指向同一个目录。

```bash
# 查看计划、最近反馈和剩余预算。
roz context --run runs/first
# 获取当前观测。
roz observe --run runs/first
# 运行第一步示例，读取执行结果。
roz exec examples/first_step.py --run runs/first
```

### 从 Python 调用

```python
from roz.runtime.client import for_run

# 连接终端 A 正在运行的会话。
client = for_run("runs/first")
# 读取观测中的控制步数。
print(client.call("observe")["observation"]["steps"])
# 查看剩余预算。
print(client.call("context")["budget"])
```

### 写一段程序

`roz exec` 读取 Python 文件，首行可用 `# roz` 加单行 JSON 声明阶段。宿主提供工具函数，脚本给 `result` 赋值返回结果。禁止导入模块、访问文件或直接读取环境。变量只在当前段内有效。

| 字段 | 含义 |
|---|---|
| `id`、`goal` | 阶段编号和目标 |
| `estimated_actions`、`timeout_s` | 预计动作数和超时。每一步仍按实际执行扣减 |
| `preconditions` | 全部通过才执行 |
| `postconditions` | 执行后核对。省略时子任务为 NOT_CHECKED |

要预先安排多段，使用 `roz plan --run runs/first --file plan.json`。文件为 `id`、`goal` 对象组成的数组。

`roz execute --run runs/first --file segment.json` 读取[单段 JSON](../../src/roz/runtime/segments/runner.py)。必须填写已有计划阶段的 `id`、源码字符串 `code`、非负整数 `estimated_actions`，以及两个条件数组 `preconditions` 和 `postconditions`。前置条件可为 `[]`，默认模式至少要给一项后置条件。

在线模型通过 [`robot` 的 `execute`](../../src/roz/runtime/policy/README.md) 提交短程序时使用 `code` 和可选的 `goal`，无需阶段编号。

### 判断结果

| 看到什么 | 如何处理 |
|---|---|
| 程序 PASS | 查子任务证据。执行完程序不代表完成任务 |
| 证据 UNKNOWN | 检查遮挡、时序和传感器，再决定是否补拍 |
| 部分执行或超时 | 先读实际步数和最近记录。不得盲目重发 |
| 已封存 | 用 `roz report` 或 [回放](replay.md)核对终局，不再下发动作 |
