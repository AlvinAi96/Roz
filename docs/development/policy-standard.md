# 混合策略

模型看首帧后决定下一步。一次观察可以接一个工具、一组只读查询，或一段连续操作。需要判断物体身份、抓持、滑移或遮挡时，先返回新图再决定。程序只读公开的结构化反馈，拿不到图片字节。

宿主先按同一权限和预算执行一次 `observe`。任务原句、这次观察的公开状态和图片一起交给模型。首帧也计入观察和工具次数。后续图片和对应的工具状态分成两条消息，一次写入同一回合。核对附图所属的回合编号后，才处理下一条请求。附图可能增加模型请求，按实际用量回执计费估算。

## 同一个入口

`Policy.run` 组装模型请求并取首帧。`Policy.handle` 检查权限、计划、命令格式和观测状态。单次查询和短程序都是 `robot` 的命令，模型可以在一个任务内交替使用。观察、规划和动作各自有代价，选择命令时看下一步需要什么反馈。

- 只量一个点，直接调用可少写一段源码。
- 先量点，再根据数值选路，可以在一个程序中完成。
- 需要判断物体是否仍在手中，先返回当前图像。

四套基准只注册 [Interface](../../src/roz/runtime/policy/interface.py)。`describe` 生成模型声明，`dispatch` 分派请求。

[逐项执行](../../src/roz/runtime/policy/operations.py)按控制器调用次数记账。[程序段执行器](../../src/roz/runtime/segments/README.md)按动作步数和程序次数记账。选择哪套执行机制取决于控制接口，与臂数没有必然关系。

## 什么时候用哪条命令

| 场景 | 命令 | 边界 |
|---|---|---|
| 换视角或复核动作 | `observe` | 读取当前状态。连续观察各路图像完全相同时可省略重复图，用 `{"resend":true}` 补发 |
| 查一个量或做一次操作 | `tool` | 执行当前基准已声明的能力 |
| 多个独立量测的参数都已确定 | `batch` | 最多 6 项，只读，逐项校验 |
| 下一步只依赖数值回执 | `execute` | 受限程序。遇拒绝、超限或异常就交回控制 |
| 记录计划、结束回合 | `plan`、`finish` | 任务由模型决定结束，原生判分留在宿主 |

`ROZ_POLICY_MODE` 默认 `hybrid`。对照模式 `tool_only` 禁止模型提交源码，LIBERO-PRO 由宿主把已授权动作包装成带估步的调用。`code_only` 用程序处理查询和动作，保留观察、计划和会话控制。

## 适配器的差异

| 基准 | 程序和反馈 |
|---|---|
| [LIBERO-PRO](../../src/roz/benchmarks/libero/README.md) | `tool` 传 `name` 和 `arguments`，`execute` 传 `segment`，保留阶段编号、估步和程序令牌 |
| [RoboTwin](../../src/roz/benchmarks/robotwin/README.md) | 操作用 `op` 命名。下降余量不足、跟踪超差或释放受阻时暂停当前程序 |
| [RoboDojo](../../src/roz/benchmarks/robodojo/README.md) | `preview` 只读试算。动作被拒、部分执行或延迟开合时暂停。`remaining` 表示剩余控制步 |
| [BEHAVIOR](../../src/roz/benchmarks/behavior/README.md) | 每次 `call` 只含一个操作键。导航后先核对新画面 |

后三套的 `batch` 传 `calls`，`execute` 传 `goal` 和 `code`。每段程序最多六次 `call`。以 RoboTwin 量测为例，像素来自本轮画面。

```json
{"command":"execute","payload":{"goal":"测量可见点","code":"result=call({'op':'measure','pixels':[[100,100]]})"}}
```

## 怎么核对

- 按操作计数的环境分别计算外层请求和内部操作。计划、被拒请求和结束也计外层次数。看 `policy_budget` 的两项余量，预留一次结束机会。任一用尽后用文字结束。
- `tool_transcript.origin` 区分宿主首帧与模型调用。`delivery` 记录交给客户端的内容，无法证明模型实际读懂图片。省图仍计请求。`same_as` 仅引用同一回执中的重复值。分别统计采集和送达的图像，保留程序输出精度和完整控制记录。
- 默认返回动作后的新图。适配器可用 `no_motion` 从公开回执确认本次直接调用未执行动作。只有相邻回包的图片数量、顺序和内容完全相同才可省图。当前仅 RoboDojo 对零步拒绝启用。用 `observe` 传 `{"resend":true}` 可补发。
- 四套基准都从[检查点](../../src/roz/runtime/checkpoint/README.md)进入仿真调试。用 `roz checkpoints` 查实际可恢复的编号和方式。离线核对旧回执只能验证相同操作前缀。
- 按[扩展规范](extension-guide.md)同步声明、分派、检查和来源摘要。运行 `python -m roz.benchmarks` 和[混合策略测试](../../tests/agent/test_hybrid.py)，确认同一基准只暴露所选模式允许的能力。
