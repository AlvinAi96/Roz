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
- 旧回合缺少预算上限时，可根据当次运行配置填写 `max_steps` 和 `max_calls`。前者限制动作步数，后者分别限制请求数和操作数。上限未知时留空，页面只显示实际计数。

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
2. 点击录像下方的彩色片段。右侧展示当时已提交的分步计划。没有计划时，显示当前程序目标或任务目标。高亮表示正在查看的操作。程序中有多次调用时，点击操作编号切换参数与反馈。
3. 选择「按请求回放」可检查没有推进控制步的查询。无录像时直接进入这种模式。页面只显示本次操作返回的画面，多机位可切换视角。复制记录时请一起保留 `policy-events.jsonl` 和 `policy-frames/`。
4. 在「详细日志」选择 Agent。展开一条请求，左侧是本次新增的输入，右侧是模型提交的参数或 Python 程序，下方是执行反馈。点击录像图标跳回该次请求，开启「只看当前片段」可对照同一请求中的多次操作。排查失败见[复核说明](evaluation.md#失败后怎么复核)。

例如 LIBERO-PRO 第 004 题，选择请求 #2 可读到白杯和布丁的两步计划。展开程序 #5，可看到模型先选定白杯，再尝试抓取。这段程序计 **1 次请求、2 次操作**。只读查询也计操作次数，可以不消耗动作步。

| 页面字段 | 怎么读 |
|---|---|
| 视频位置 | LIBERO-PRO 按已核验的控制步定位，BEHAVIOR 每 6 步采样，RoboDojo 按实际推进的操作对齐三路相机。RoboTwin 独立机位按步数估算 |
| 动作步预算 | 已扣除步数与收到回执的步数可能不同。恢复现场不会返还预算 |
| 请求次数预算 | 宿主首帧、计划、工具、批量查询、程序和结束请求各计一次。后续被拒绝的请求也可能已扣次数 |
| 操作次数预算 | 按实际提交给控制器的操作逐项计数。计划不消耗操作。手工提交程序的本地会话仍显示程序提交数 |
| 调用耗时 | 工具按开始记录计次，只有带计时的回执参与耗时统计。Agent 等待时间从上次回复发出算到本次请求到达 |
| Token 与费用 | ↓ 为输入，↑ 为输出。悬停查看缓存量，缓存已含在输入中。总费用是等效 API 估价，缺失值用「—」表示 |
| 终局 | 顶部展示宿主原判，人工复核结果另列。回执中的 `main` 指从初态开始的执行路径，与 Git 分支无关 |

### 为什么有些 Agent 行不显示 Token

模型服务按会话更新用量。页面先核对累计值、去掉重复更新，再对照请求时间。两次更新之间只有一条已回复的模型请求时，行内显示该次增量。这个对应关系来自时序，服务没有提供逐条工具调用的账单。

多条请求共用一次更新时，页面标出请求范围，悬停查看合计。无法单独归属的用量只计入顶部总量。仅有回合总数或时序不完整时，行内显示「—」。

网页只展示可核对的交互片段。查看初始提示词、工具声明及送达图片的顺序，见[读取模型交互记录](../../src/roz/agent/README.md#读取模型交互记录)。
