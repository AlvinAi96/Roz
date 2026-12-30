# 在网页中回放任务

`roz view` 只读已有记录，无需启动模型或仿真器。打开终端输出的 `viewer` 地址，查看完按 `Ctrl+C` 停止服务。按[实测版本](../benchmarks/README.md#复现实验)重跑后，请用当前分支的 `roz view` 打开记录。

**继续已冻结的批次时，请保留原版本。** `roz evaluate` 会核对源码和网页文件的摘要。可以在另一个工作目录用新版查看器打开旧记录，无需修改原评测目录。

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
| [LIBERO-PRO](../../scripts/libero/README.md) | 包含 `run.json` 和 `events.jsonl`，有请求记录时可逐条查看操作 |
| [RoboTwin](../../scripts/robotwin/README.md) | 包含已完成的 `result.json`，其中 `native` 是任务判定 |
| [RoboDojo](../../scripts/robodojo/README.md) | 包含复核生成的 `verified.json`，其中 `success` 和 `score` 分别表示是否通过和得分 |
| [BEHAVIOR](../../scripts/behavior/reproduce/README.md) | 包含已完成的 `result.json`，其中 `case` 标明任务与实例 |

## 查看 Roz 批次和阶段回放

桌面示例和 LIBERO-PRO 的 `plan.json` 列出一批用例。BEHAVIOR 的同名文件用于固定评测配置，打开单个回合请用上面的 `--run`。

```bash
# 选择桌面示例的一个初态，查看执行前后的数值观测。
roz view --plan "$OUT/plan.json" --port 0

# 浏览 LIBERO-PRO 批次，查看保存的相机画面。
roz view --plan "$OUT/batch/plan.json" --port 0

# 已渲染双机位录像时，同时加载视频和同名的时间信息文件。
roz view --plan "$OUT/batch/plan.json" --demos "$OUT/video" --port 0
```

## 把多个批次放在同一页

在各次运行的共同上级目录新建 `replays.json`。每个条目选一个回合，`id` 不能重复。下面的示例从一个 LIBERO-PRO 批次选出黑碗任务，再加入两次原生运行。按自己的目录改写这些相对路径。

```json
{
  "schema": "roz.replay.v1",
  "cases": [
    {
      "id": "bowl-01",
      "plan": "libero/batch/plan.json",
      "case": "spatial-06-36",
      "demos": "libero/video"
    },
    {"id": "roller-01", "run": "robotwin/example", "label": "双臂抓住滚筒"},
    {"id": "can-01", "run": "behavior/formal/picking_up_trash-01"}
  ]
}
```

```bash
# 在清单所在目录启动总览，浏览器只需打开一个地址。
roz view --catalog replays.json --port 8766
```

- `plan` 指向 Roz 批次，`case` 选题，默认与 `id` 相同。`demos` 可省略。提供[双机位录像](../../scripts/libero/README.md#回放)时须保留同名 JSON，页面会核对用例、封存结果和视频摘要。
- `run` 指向 RoboTwin、RoboDojo 或 BEHAVIOR 的已完成回合。附带录像时填写 `video` 和 `video_sha256`。只有使用对应脚本生成录像时，才将 `sync` 分别填为 `twin-replay`、`dojo-merged`、`behavior-sampled`。省略 `sync` 仍可播放，需手动选择请求。
- `label` 和 `group` 可补充任务名与类别。`started`、`ended` 是评测起止的 Unix 秒数。页面按上海时间展示，耗时包含模型等待。`poster` 和 `poster_sha256` 可指定 JPG 封面。路径不能越出清单目录或经过符号链接。

```bash
# 读取录像和封面的 SHA-256，把每行第一列分别填入对应的摘要字段。
sha256sum robotwin/replay.mp4 robotwin/cover.jpg
```

服务只监听本机。在另一台电脑查看时，可通过 SSH 转发端口，保留该终端并打开 `http://127.0.0.1:8766/`。

```bash
# 在自己的电脑上执行，将 user@server 换成远程登录地址。
ssh -N -L 8766:127.0.0.1:8766 user@server
```

## 从请求定位操作

1. 在总览筛选基准、任务或原判，点击卡片。开启「连播」后，播放器按筛选顺序切到下一题。
2. 点击录像下方的彩色片段，查看当时的计划和执行内容。一段程序可以连续调用多个工具，点击操作编号看各自的参数与回执。没有分步计划时，页面明确标出任务或程序目标的来源。
3. 选择「按请求回放」可检查没有推进控制步的查询。无录像时直接进入这种模式。页面只显示本次操作返回的画面，多机位可切换视角。复制记录时请一起保留 `policy-events.jsonl` 和 `policy-frames/`。
4. 在「详细日志」中展开输入、Agent、工具或其他事件。点击录像图标跳回该次请求，开启「只看当前片段」可对照同一请求中的多次操作。排查失败见[复核说明](evaluation.md#失败后怎么复核)。

| 页面字段 | 怎么读 |
|---|---|
| 视频位置 | LIBERO-PRO 按已核验的控制步定位，BEHAVIOR 每 6 步采样，RoboDojo 按实际推进的操作对齐三路相机。RoboTwin 独立机位按步数估算 |
| 动作步预算 | 已扣除步数与收到回执的步数可能不同。恢复现场不会返还预算 |
| 程序提交或操作次数 | 本地会话按提交的程序计数。原生回合按实际操作计数，批量查询也会产生多次操作 |
| 调用耗时 | 工具按开始记录计次，只有带计时的回执参与耗时统计。Agent 等待时间从上次回复发出算到本次请求到达 |
| Token 与费用 | 模型服务的用量回执单独按时间排列。一次请求和一次计费不一定对应。费用为等效 API 估价，缺失值用「—」表示 |
| 终局 | 顶部展示宿主原判，人工复核结果另列。回执中的 `main` 指从初态开始的执行路径，与 Git 分支无关 |
