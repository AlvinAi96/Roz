# 在网页中回放任务

`roz view` 只读已有记录，无需启动模型或仿真器。打开终端输出的 `viewer` 地址，查看完按 `Ctrl+C` 停止服务。按[实测版本](../benchmarks/README.md#复现实验)重跑后，请用当前分支的 `roz view` 打开记录。

## 查看单个回合

`--run` 指向**一次运行的目录**。以下路径沿用各基准示例中的环境变量，换终端后请改成实际路径。选择对应的一条命令执行。

```bash
# 查看 LIBERO-PRO 黑碗搬运任务。
roz view --run "$OUT/batch/cases/spatial-06-36/run" --port 0

# 查看 RoboTwin 的抓取滚筒任务。
roz view --run "$WORK/example" --port 0

# 查看 RoboDojo 的首题，按操作切换头部和双腕画面。
roz view --run "$WORK/runs/arrange_largest_number" --port 0

# 查看 BEHAVIOR 正式评测中第一次抓取汽水罐的记录。
roz view --run "$P/runs/${SERIES:-repro1}/formal/picking_up_trash-01" --port 0
```

| 运行示例 | 怎样确认选对了目录 |
|---|---|
| [LIBERO-PRO](../../scripts/libero/README.md) | 包含 `run.json` 和 `events.jsonl`。先打开阶段回放，点击「按请求回放」查看模型调用 |
| [RoboTwin](../../scripts/robotwin/README.md) | 包含已完成的 `result.json`，其中 `native` 是任务判定 |
| [RoboDojo](../../scripts/robodojo/README.md) | 包含复核生成的 `verified.json`，其中 `success` 和 `score` 分别表示是否通过和得分 |
| [BEHAVIOR](../../scripts/behavior/reproduce/README.md) | 包含已完成的 `result.json`，其中 `case` 标明任务与实例 |

## 从请求定位操作

后三套基准直接打开请求回放。四套基准都从 `policy-events.jsonl` 读取请求、操作参数和工具回执，从 `policy-frames/` 读取对应画面。复制运行记录时要一起保留。

1. 在「请求与操作」里选择一条请求。如果是程序，点击下方各个操作编号，对照代码、调用参数和回执。
2. 拖动进度条逐项查看画面。有多个机位时可切换视角。查询可能没有新图，页面只显示该操作返回的图。
3. 点击「诊断记录」中的条目定位异常。一次操作可能只完成一部分，整题是否通过看页面顶部的回合判定。

播放按操作顺序切换图片。一次操作可能执行多个控制步，播放时长不能用来计算任务耗时。要逐步核对机器人动作，见[复核说明](evaluation.md#失败后怎么复核)。

## 查看 Roz 批次和阶段回放

`--plan` 读取 Roz 批次计划。桌面示例和 LIBERO-PRO 支持这种格式。BEHAVIOR 的同名文件用于固定评测配置，查看回合请用上面的 `--run`。

```bash
# 浏览桌面示例中的两个初态。
roz view --plan "$OUT/plan.json" --port 0

# 浏览 LIBERO-PRO 批次并选择回合。
roz view --plan "$OUT/batch/plan.json" --port 0
```

点击「打开回放与过程记录」，选择一个阶段查看原计划和程序。已[渲染 LIBERO-PRO 双机位录像](../../scripts/libero/README.md#回放)时，在第二条命令末尾加 `--demos "$OUT/video"`，可按程序定位录像。

| 页面字段 | 怎么读 |
|---|---|
| 动作步预算 | 已扣除的控制步与收到回执的步数可能不同 |
| 程序提交预算 | 一个阶段可以提交多段程序，每段可执行多个控制步 |
| 阶段状态 | 看最后一次阶段检查结果，整题看宿主封存的终局 |
| 事件和分支 | `#` 定位日志。`main` 为初始路径，开发恢复会新开分支 |
| 工具耗时 | 调用次数按开始记录计，时长只统计有计时的回执 |
