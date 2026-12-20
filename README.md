# Roz · 机器人仿真与分段编程

[LIBERO-PRO 单臂](#libero-pro-40-题) · [RoboTwin 双臂](#robotwin-20-clean-50-题) · [运行指南](docs/dual-arm.md)

Roz 根据相机画面分段规划机械臂动作，执行后检查反馈，再决定下一步。LIBERO-PRO 使用分段 Python 程序，RoboTwin 使用双臂同步控制工具。

[Roz C 感知修订](https://github.com/AlvinAi96/Roz/commit/518db433da70645cecba8bff7644686f17c2274e) 于 2026-12-18 00:14（北京时间）提交，增加同帧多候选比较和换视角复核。

## LIBERO-PRO 40 题

**LIBERO 原生判定成功率 37/40（92.5%）** · **人工复核后任务完成率 40/40（100%）**

平均每题 **371.70 秒**（约 6 分 12 秒） · 平均每题 **2,446,536 Token** · [查看三题复核依据与截图](artifacts/acceptance/libero-pro-40.md#三题人工复核)

| 套件 | 原&#8288;生&#8288;成&#8288;功&#8288;率 | 平&#8288;均&#8288;耗&#8288;时 | 平&#8288;均&nbsp;Token | 平&#8288;均&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;非&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;输&#8288;出&nbsp;Token | 估&#8288;价&#8288;/&#8288;题 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Spatial | 100% | 279.24&nbsp;s | 1,679,950 | 1,602,250 | 74,352 | 3,349 | $1.37 |
| Object | 100% | 280.42&nbsp;s | 1,594,753 | 1,518,394 | 72,804 | 3,554 | $1.33 |
| Goal | 100% | 390.19&nbsp;s | 2,770,385 | 2,679,972 | 84,640 | 5,772 | $1.98 |
| Long | 70% | 536.94&nbsp;s | 3,741,056 | 3,644,028 | 87,737 | 9,291 | $2.53 |
| 总体 | 92.5% | 371.70&nbsp;s | 2,446,536 | 2,361,161 | 79,884 | 5,492 | $1.80 |

[GPT-6.3 Astra medium · Standard 短上下文](https://developers.openai.com/api/docs/models/gpt-6.3-astra)（美元/百万 Token） · 缓存输入 0.40 · 非缓存输入 8 · 输出 40 · [实测用量](artifacts/acceptance/libero-pro-40/tokens.json)

[实际跑评测](#实际跑-libero-pro-benchmark) · [看成绩和视频](#3-看成绩和可视化回放)

成绩合并了不同修订的实测记录。详见[逐题成绩和版本时间线](artifacts/acceptance/libero-pro-40.md) · [感知示例](artifacts/acceptance/libero-pro-40.md#两道识别题的实测画面) · [回放指南](docs/replay.md) · [离线核验](artifacts/README.md#离线核验)

## RoboTwin 2.0 Clean 50 题

**原生判定成功率 40/50（80%）** · 10 题失败 · 0 题未判定

平均每题 **132.26 秒**（约 2 分 12 秒） · **552,578 Token** · 预估 **$0.50**

| 题号 | 原&#8288;生&#8288;成&#8288;功&#8288;率 | 平&#8288;均&#8288;耗&#8288;时 | 平&#8288;均&nbsp;Token | 平&#8288;均&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;非&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;输&#8288;出&nbsp;Token | 估&#8288;价&#8288;/&#8288;题 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01–10 | 90% | 165.33&nbsp;s | 668,960 | 635,772 | 31,982 | 1,205 | $0.56 |
| 11–20 | 80% | 159.71&nbsp;s | 884,115 | 841,849 | 40,928 | 1,338 | $0.72 |
| 21–30 | 80% | 106.74&nbsp;s | 457,596 | 423,728 | 32,921 | 948 | $0.47 |
| 31–40 | 70% | 108.31&nbsp;s | 382,472 | 354,249 | 27,310 | 913 | $0.40 |
| 41–50 | 80% | 121.17&nbsp;s | 369,748 | 347,014 | 21,565 | 1,169 | $0.36 |
| 总体 | 80% | 132.26&nbsp;s | 552,578 | 520,522 | 30,941 | 1,115 | $0.50 |

GPT-6.3 Astra medium · SAM 3 · Aloha-AgileX。每题只执行一个有效初态。49 题用 seed 2，第 30 题因初态不稳定顺延到 seed 5，原生判定失败。按 50 个完整回合分别计时，含失败。估价沿用上方单价。

[逐题结果](docs/robotwin-clean-50.md) · [按任务类型](docs/robotwin-clean-50.md#按任务类型) · [在线评测](docs/dual-arm.md#在线评测) · [离线复现](docs/dual-arm.md#离线复现) · [50 条 MP4](https://github.com/AlvinAi96/Roz/tree/media/robotwin-clean-50) · [实测用量](artifacts/acceptance/robotwin-clean-50/results.json)

## 实际跑 LIBERO-PRO Benchmark

从仓库根目录用 Bash 执行。建议先跑一题，确认能看到机械臂的观测和执行记录，再跑全套。每题从指定初态启动仿真，Codex 根据当次 RGB-D 画面在线编写并执行程序，结束后由 LIBERO 独立评分。**加上 `--run` 会调用在线模型并消耗额度。**

### 1. 准备环境

按[安装说明](docs/installation.md)准备 Linux、Python 3.12、NVIDIA EGL、LIBERO-PRO、SAM 3 权重和 PyRoki。确认 Codex CLI 已登录并可用[评测配置](artifacts/acceptance/libero-pro-40/config.json)指定的模型。脚本会启动和关闭 SAM 3、PyRoki 服务，无需先运行示例程序或手动开服务。

```bash
# 按本机安装位置填写三个绝对路径
export SAM_PYTHON=/absolute/path/to/sam3-env/bin/python
export IK_PYTHON=/absolute/path/to/pyroki-env/bin/python
export SAM_WEIGHTS=/absolute/path/to/sam3.pt
codex login status
PY="$PWD/.venv/bin/python"
R="$PWD/artifacts/acceptance/libero-pro-40"
OUT=$(mktemp -d "$HOME/roz40.XXXXXX")
echo "保存这个输出目录，稍后查看结果 $OUT"
# 全新环境可使用空目录。已有开发记录时，将 DEV 指向实际记录目录。
DEV="$OUT/development"
mkdir -p "$DEV"
```

### 2. 跑一题或全部 40 题

**先跑一题。** 下面让 Agent 把饼干盒旁的黑碗放进盘子。第一条 Python 命令只冻结计划，确认输出的任务数为 1 后再执行第二条。可从[任务清单](artifacts/acceptance/libero-pro-40/tasks.json)选择其他 `case.id`，换题时使用新的输出子目录。

```bash
JOB="$OUT/one"
CASE=spatial-06-36
"$PY" "$R/reproduce.py" current "$JOB" --development "$DEV" --single --case "$CASE"
"$PY" "$R/reproduce.py" current "$JOB" --development "$DEV" --single --case "$CASE" --run
```

**跑全套。** 可以直接从第 1 步跳到这里。省略 `--case` 会用当前 Roz C 对四个套件各跑 10 题，包括上面试跑的那一题。全套成绩独立计算，不沿用试跑或历史结果。

```bash
JOB="$OUT/full"
"$PY" "$R/reproduce.py" current "$JOB" --development "$DEV" --single --run
```

`--single` 表示在 GPU 0 上串行执行。使用四张卡时去掉该参数，渲染使用 GPU 0、1、2、3，分割使用 0、0、2、3。更换并发配置时另建目录。若 `execution-state.json` 显示 `waiting_for_quota`，额度恢复后用相同目录和原命令继续。已启动但未封存的任务需先检查日志。

### 3. 看成绩和可视化回放

保留上一步的 `JOB`。新开终端时回到仓库根目录，重新设置 `PY="$PWD/.venv/bin/python"` 和 `JOB`（保存的输出目录加上 `/one` 或 `/full`）。批次封存后执行以下命令。

```bash
BATCH="$JOB/current/batch"
PLAN="$BATCH/plan.json"
"$PY" -m roz evaluate report --plan "$PLAN" --summary
"$PY" -m roz view --plan "$PLAN" --port 0
```

先看**封存覆盖**是否达到 1/1 或 40/40，再看**原生终局**和**全计划成功率**。打开终端打印的 `viewer` 网址，从批次首页点进任务，查看相机观测、阶段目标、Python 源码和工具反馈。某段程序执行成功并不保证整题通过。按 Ctrl+C 关闭查看器。

| 想查什么 | 文件位置 |
|---|---|
| 批次成绩、进度与服务日志 | `$BATCH/report.json`、`$BATCH/execution-state.json`、`$JOB/current/sam0.log` 和 `ik0.log` |
| 单题原生判定和耗时 | `$BATCH/cases/<任务编号>/result.json` 中的 `task_status` 与 `wall_s` |
| 程序、观测和模型用量 | 单题目录下的 `run/artifacts/segments/`、`run/artifacts/sensing/` 和 `run/artifacts/model_calls/` |

**可选，生成双相机视频。** 默认查看器可直接浏览已保存的观测。安装 FFmpeg 后，可离线重放整批已确认动作，生成每题的主相机与腕部相机并排 MP4。视频目录放在封存目录外。

```bash
VIDEO="$JOB/videos"
MUJOCO_GL=egl PYOPENGL_PLATFORM=egl MUJOCO_EGL_DEVICE_ID=0 \
  __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json \
  "$PY" scripts/render_evaluation_video.py --plan "$PLAN" --out "$VIDEO"
"$PY" -m roz view --plan "$PLAN" --demos "$VIDEO" --port 0
```

可直接播放 `$VIDEO/<任务编号>.mp4`，也可在网页里点击阶段定位对应程序。渲染会核对动作步数、机器人状态和原生终局，需要完整且可重放的记录。视频省去模型等待时间，实际耗时以 `wall_s` 为准。详见[回放指南](docs/replay.md)。

## 轻量示例，先走一步

使用 Linux、Python 3.12，在仓库根目录打开两个终端。下面只让轻量环境向前走一步，不用显卡，不调用模型。

**终端 A** 安装并启动会话，看到本机网址后保持终端打开。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
roz run --config configs/tabletop.yaml --run runs/first-session
```

**终端 B** 读取状态，执行[示例程序](examples/first_step.py)，封存后打开回放。

```bash
source .venv/bin/activate
roz observe --run runs/first-session
roz exec examples/first_step.py --run runs/first-session
roz finish --run runs/first-session
roz view --run runs/first-session --port 0
```

观察 `steps` 从 0 变为 1。程序输出中有 `[0, 1]`，程序状态应为 PASS。示例没有设置抓取目标，子任务显示 NOT_CHECKED，终局显示 FAIL。封存后终端 A 自动退出。打开终端 B 打印的网址，查看程序、动作和画面，按 Ctrl+C 退出查看器。再次运行请换新目录。

## 手写程序示例，蓝罐入篮

先按[安装说明](docs/installation.md)准备 LIBERO-PRO，启动 SAM 3 和 PyRoki。把两个服务的绝对路径填到[手动配置](configs/libero_can_manual.yaml)。在已激活虚拟环境的两个终端中操作。

```bash
# 终端 A
roz run --config configs/libero_can_manual.yaml --run runs/can-local

# 终端 B，等 A 显示会话地址后再执行
roz exec examples/can_to_basket.py --run runs/can-local
roz finish --run runs/can-local
roz report --run runs/can-local
```

[这个程序](examples/can_to_basket.py) 明确指定蓝罐和篮子，用于调试传统抓放。它会根据当前画面选方向、核对抬升、测量篮口并放置。程序失败也要封存，等终端 A 退出再读报告中的 task.status。它和在线模型独立规划的成绩分开统计。

## 去哪里找结果

| 想看什么 | 位置 |
|---|---|
| 本次运行的程序和输出 | `runs/first-session/artifacts/segments/001/` 下的 program.py、stdout.txt 和 result.json |
| 哪一步出现问题 | 回放的调试页，或按编号查看 [run.sqlite](src/roz/records/README.md) 和导出的 `events.jsonl` |
| 扣了多少步、调用了几次模型 | `roz report --run runs/first-session` |
| 批次跑了几例、通过几例 | `roz evaluate report --plan <批次目录>/plan.json --summary` |
| LIBERO-PRO 40 题结果与观测 | [验收产物索引](artifacts/README.md) |

## 继续使用或开发

通用操作、工具条件及案例经验的写法见[技能规范](docs/skill-standard.md)。抓取、持物与放置的调用说明见[工具操作指南](docs/tool-guides.md)。

- 换真实物理仿真环境，先按[安装说明](docs/installation.md)准备 Robosuite 或 LIBERO-PRO，再看[任务配置](configs/README.md)。配置中的 `agent: codex` 会启动在线模型并消耗额度。
- 自己写程序，先看[接口和失败处理](docs/api.md)，再看[操作 Skill](.agents/skills/robot-use/SKILL.md)。
- 读代码，从 [cli.py](src/roz/cli.py) 到[运行层](src/roz/runtime/README.md)，沿工具名进入[感知与控制](src/roz/tools/README.md)和[环境](src/roz/envs/README.md)。

| 目录 | 内容 |
|---|---|
| `configs/`、`examples/` | 启动配置、安装锁和[示例程序](examples/README.md) |
| `skills/` | [已验证技能](skills/README.md)，由开发配置按需加载 |
| `src/roz/` | [编程策略](src/roz/agent/README.md)、运行与控制、[记忆](src/roz/memory/README.md)、[记录](src/roz/records/README.md)、[评测](src/roz/eval/README.md)、[回放](src/roz/web/README.md) |
| `tests/`、`scripts/` | 模块回归和离线复核脚本 |
| `runs/`、`artifacts/` | 本地生成的运行目录、验收图片和证据索引 |
| `docs/` | 安装、技术接口、评测和来源说明 |

[开发约定](AGENTS.md) · [来源与依赖](docs/provenance.md) · [MIT 许可](LICENSE)
