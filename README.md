<h1 align="center">
  <img src="docs/assets/roz-banner.png" width="480" alt="Roz — An Open-Source Robot-Use Agent">
</h1>

## 1. 项目介绍

Roz 是一个开源的 Robot Use Agent（RUA）具身智能体项目，以 **Code as Policies** 为核心。模型读懂自然语言指令后，可以直接调用感知、规划、操作和检查工具，也可以编写受限的 Python 短程序组合这些工具，控制机器人在仿真环境中完成任务。

以“把饼干盒旁边的黑碗放到盘子上”为例。模型先根据饼干盒的位置，从画面中的几只碗里找出目标，再选择抓取点，控制机械臂把黑碗移到盘子上。松开夹爪后，模型重新观察，确认黑碗是否放稳，决定是否需要调整。

### 核心贡献

- **采用 Plan-and-Execute 模式，支持动态调整计划。** 模型先将任务拆解为多个可验证的阶段，再根据执行过程中的最新观测、动作反馈和剩余预算调整后续计划。
- **支持单次工具调用与多步程序混合执行。** 需要看新画面时，模型可以先执行一步。动作能由数值反馈确定时，可以写一段短程序连续调用工具。四套基准都[逐项检查并执行](docs/architecture.md#宿主怎样执行请求)。
- **决策不使用仿真特权信息和任务级先验知识。** 为贴近真实机器人的工作条件，模型仅依据任务指令、本轮传感器观测、硬件标定和执行反馈行动，不读取仿真真值、成功标记或历史任务解法。
- **支持任务执行全过程追溯与前端可视化回放。** 在[网页回放](#7-前端可视化回放)中，可以沿时间线对照相机画面、模型生成的程序、工具调用和机器人实际动作，定位哪一步偏离了预期。
- **支持基于快照检查点（Checkpoint）的现场恢复与分段调试。** 四套基准共用[调试入口](src/roz/runtime/checkpoint/README.md)。恢复动作前的现场，单独验证改动。无法直接还原的场景可按已确认的动作重建。
- **采用模块化架构，支持按需扩展。** Roz 将智能体决策逻辑与仿真环境、机器人本体解耦，开发者可复用统一的[决策入口](src/roz/runtime/policy/README.md)，接入新的仿真基准和机器人本体，或按[扩展指南](docs/development/extension-guide.md)添加工具（Tool）、技能（Skill）和运行时检查（Check）。
- **跨仿真平台和机器人本体执行任务。** Roz 在四套基准上完成了 [134 个回合的评测](#5-评测结果)，覆盖单臂、双臂和移动双臂机器人。

| 基准 | 原&#8288;判&#8288;成&#8288;功&#8288;率 | 平&#8288;均&#8288;耗&#8288;时 | 平&#8288;均&nbsp;Token | 平&#8288;均&nbsp;Token&nbsp;费&#8288;用 |
|---|---:|---:|---:|---:|
| [LIBERO-&#8288;PRO](docs/benchmarks/libero.md) | 90.0% | 272.5&nbsp;秒 | 674,758 | $0.505 |
| [RoboTwin](docs/benchmarks/robotwin.md)&#8288;（Clean） | 72.0% | 154.2&nbsp;秒 | 276,040 | $0.262 |
| [RoboDojo](docs/benchmarks/robodojo.md)&#8288;（布&#8288;局&nbsp;0） | 82.4% | 571.8&nbsp;秒 | 2,353,486 | $1.561 |
| [BEHAVIOR](docs/benchmarks/behavior.md)&#8288;（抓&#8288;取） | 100.0% | 395.7&nbsp;秒 | 354,046 | $0.357 |

各项均值按单个回合计算，包含失败回合。Token 计入输入和输出，缓存输入只计一次。费用按[项目费率](docs/benchmarks/README.md#费用怎么算)估算，单位为美元。

**核心文档**　[文档导读](docs/README.md) · [技术导读](docs/architecture.md) · [源码导航](src/roz/README.md) · [可用与不可用信息清单](docs/development/information-access.md) · [工具清单](src/roz/tools/README.md)

## 2. 最低运行要求与硬件选型

**跑通[入门示例](examples/README.md)** 只需 Linux、Python 3.12 和 CPU。单核已验证，建议给项目留 1 GiB 内存和 1 GiB 磁盘。无需显卡、仿真资产或模型账号。

**跑仿真** 可以只装一套，指定一张主卡，建议从单题开始。下表为 RTX 4090 上单题的主卡显存采样峰值和建议预留量。未逐档验证最小显存。

| 基准 | 使用 GPU 的组件 | 主卡显存峰值 | 建议预留显存 | 建议预留磁盘空间 |
|---|---|---:|---:|---:|
| [LIBERO-PRO](scripts/libero/README.md) | MuJoCo 渲染、SAM 3 分割 | 7.1 GiB | 16 GiB | 20 GiB |
| [RoboTwin](scripts/robotwin/README.md) | SAPIEN 渲染、SAM 3 分割 | 8.9 GiB | 16 GiB | 25 GiB |
| [RoboDojo](scripts/robodojo/README.md) | Isaac Sim 渲染、cuRobo 规划 | 10.1 GiB | 16 GiB | 100 GiB |
| [BEHAVIOR](scripts/behavior/README.md) | OmniGibson 渲染、物理和手臂规划 | 13.5 GiB | 24 GiB | 100 GiB |

建议预留的磁盘空间包含环境、权重和本次任务所需的资产。录像、检查点和临时文件另留空间。见[实测占用与开跑前检查](docs/guides/installation.md#开跑前检查)。

- **决策模型** 通过 Codex CLI 在线调用 `gpt-6.3-astra`，推理强度为 `medium`，不占本机显存。[如何换模型](configs/README.md#换模型)
- **分割与规划**　SAM 3 实测最高 6.0 GiB，已计入表中。PyRoki 逆解使用 CPU。
- **可选的 [π₀.₅](docs/guides/installation.md#可选服务)** 用两组模拟输入单独推理，显存峰值约 7.3 GiB。权重和环境另留 16 GiB 磁盘。四套默认评测均未启用。

## 3. 环境搭建

先准备 Git 和 [uv](https://docs.astral.sh/uv/)。基础安装就能查看配置、导出任务清单和离线试跑。

```bash
# 克隆 Roz 仓库并检出 roz1.1 分支。
git clone --branch roz1.1 https://github.com/AlvinAi96/Roz.git
# 进入仓库根目录，后续命令都从这里运行。
cd Roz

# 创建带有 pip 的 Python 3.12 虚拟环境。
uv venv --python 3.12 --seed .venv
# 在当前终端激活虚拟环境。
source .venv/bin/activate
# 以可编辑模式安装 Roz，修改源码后无需重新安装。
python -m pip install -e .

# 查看四套基准的模型、推理强度、调用模式和时间上限。
roz config
# 统计四套基准各有多少个回合。
python -m scripts.benchmarks
```

开发前先[安装测试依赖](tests/README.md#安装测试依赖)。跑仿真时，按[安装说明](docs/guides/installation.md)和第 6 节准备需要的基准。模型、资产和运行记录放在仓库外。

## 4. 示例运行

### 先用 CPU 验证安装

这个[批量示例](examples/README.md#2-批量执行任务)会运行两次同一个程序。两次试跑中，方块的起始位置不同。可以打开 [Notebook](examples/quickstart.ipynb) 依次运行，也可以从仓库根目录执行以下命令。

```bash
# 创建开发记录目录 runs 和存放试跑结果的目录。
mkdir -p runs "$HOME/roz-runs"
# 用时间戳为本次试跑指定独立的输出目录。
OUT="$HOME/roz-runs/quickstart-$(date +%s)"

# 将两个场景的随机种子、示例程序和执行预算固定到评测计划中。
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
# 在 CPU 上按计划执行两个单步用例。
roz evaluate run --plan "$OUT/plan.json"
# 分别查看两个用例的执行状态和任务判定。
roz evaluate report --plan "$OUT/plan.json" --summary
```

两条样例都只移动一步。预期执行状态为 `completed`，任务判定为 `FAIL`，用来核对程序能否区分“执行完毕”和“完成目标”。

### 在 LIBERO-PRO 中把黑碗放到盘子上

任务 `spatial-06-36` 使用 Panda 单臂，初态编号为 36。环境提供的原始指令如下。

> pick the akita black bowl next to the cookies box and place it on the plate

先按[单臂运行说明](scripts/libero/README.md)安装 LIBERO-PRO、SAM 3 和 PyRoki，设置 `SAM_PYTHON`、`SAM_WEIGHTS` 和 `IK_PYTHON`。以下命令使用第 0 张显卡，会调用在线模型。

```bash
# 加载当前分支的 Roz，允许模型混用单次工具调用和短程序。
export PYTHONPATH="$PWD/src:$PWD" ROZ_POLICY_MODE=hybrid
# 指定开发记录目录，用于检查评测初态是否在开发时用过。
DEV="$HOME/roz-runs/development"
# 用时间戳为本次黑碗搬运任务指定独立的输出目录。
OUT="$HOME/roz-runs/bowl-$(date +%s)"
# 首次运行时创建开发记录目录。
mkdir -p "$DEV"

# 在 GPU 0 上启动仿真，调用在线模型将饼干盒旁的黑碗放到盘子上。
python scripts/libero/run.py --case spatial-06-36 --gpu 0 \
  --development-root "$DEV" --output "$OUT" --run

# 查看这次搬运的执行状态和任务判定。
roz evaluate report --plan "$OUT/batch/plan.json" --summary
```

1. 运行程序固定任务、初态和策略版本，把指令与第一张图一起发给模型。
2. 模型根据画面测量黑碗和盘子，核对目标后规划抓取。一次请求可以执行多步动作。
3. 机器人执行后返回新的观测。模型检查放置结果，选择继续或结束。
4. 查看终端最后一行的任务编号、`PASS` 或 `FAIL` 和用时。`completed` 只说明程序已结束。

**第 001 题通过**　[本次实跑](docs/benchmarks/libero.md#逐题结果)共 10 次 `robot` 请求、12 项操作、493 个控制步，从启动到退出 191.8 秒。

已有开发记录时，`DEV` 要指向实际开发目录，以检查初态是否重复。

## 5. 评测结果

四套基准均在本地评测，模型为 `gpt-6.3-astra`，推理强度为 `medium`。每回合从进程启动计时到退出，含模型推理等待。[平均耗时、Token 和费用](#核心贡献)

| 基准 | 机器人 | 评&#8288;测&#8288;范&#8288;围 | 原&#8288;判&#8288;成&#8288;功&#8288;率 | 复&#8288;核&#8288;后&#8288;成&#8288;功&#8288;率 | 逐&#8288;题&#8288;录&#8288;像 |
|---|---|---|---:|---:|---:|
| [LIBERO-&#8288;PRO](docs/benchmarks/libero.md) | Panda 单臂 | 4 组各 10 题 | 36/40（90.0%） | 38/40（95.0%） | [40&nbsp;段](docs/benchmarks/libero.md#逐题结果) |
| [RoboTwin](docs/benchmarks/robotwin.md) | Aloha-&#8288;AgileX&nbsp;双&#8288;臂 | Clean 50 题 | 36/50（72.0%） | 44/50（88.0%） | [50&nbsp;段](docs/benchmarks/robotwin.md#逐题结果) |
| [RoboDojo](docs/benchmarks/robodojo.md) | X5 双臂 | Agent&nbsp;Track&nbsp;34&nbsp;题 | 28/34（82.4%） | 30/34（88.2%） | [34&nbsp;段](docs/benchmarks/robodojo.md#逐题结果) |
| [BEHAVIOR](docs/benchmarks/behavior.md) | R1 Pro 移动双臂 | 2&nbsp;项&#8288;抓&#8288;取&#8288;各&nbsp;5&nbsp;回&#8288;合 | 10/10&#8288;（100.0%） | 10/10&#8288;（100.0%） | [10&nbsp;段](docs/benchmarks/behavior.md#逐题结果) |

**对外比较采用环境原判。** 110 个通过回合沿用原判。人工只复核了未通过的 24 个回合，其中 12 个符合任务指令。[复核依据与逐题分析](docs/benchmarks/README.md#失败回合怎么复核)

RoboDojo 在此按 34 题等权统计，[同类项目对比](docs/benchmarks/robodojo.md#同类项目)按四类任务等权统计。BEHAVIOR 只评测抓取子目标。

## 6. 怎么复现评测

按[评测说明](docs/benchmarks/README.md#复现实验)核对各套使用的版本、任务清单、初态和判据。先跑每套的第一题。

[LIBERO-PRO](scripts/libero/README.md) · [RoboTwin](scripts/robotwin/README.md) · [RoboDojo](scripts/robodojo/README.md) · [BEHAVIOR](docs/benchmarks/behavior.md#复现)

## 7. 前端可视化回放

跑完[第 4 节的示例](#4-示例运行)后，在同一终端执行对应的回放命令。若已更换终端，请把 `$OUT` 替换为那次运行的输出目录。

```bash
# 查看 CPU 示例的两次试跑记录。
roz view --plan "$OUT/plan.json" --port 0
```

```bash
# 查看 LIBERO-PRO 黑碗搬运任务的观测和操作记录。
roz view --plan "$OUT/batch/plan.json" --port 0
```

在浏览器中打开终端输出的 `viewer` 地址，选一个回合，点击「打开回放与过程记录」。CPU 示例可查看程序和执行结果，黑碗示例还可点击「播放观测」查看相机画面。回到终端按 `Ctrl+C` 停止服务。

若已[渲染 LIBERO-PRO 双机位录像](scripts/libero/README.md#回放)，在第二条命令末尾加上 `--demos "$OUT/video"` 即可同步播放。

**四套基准都支持按请求回放。** LIBERO-PRO 在回合页点击「按请求回放」。RoboTwin、RoboDojo 和 BEHAVIOR 使用 `roz view --run "$RUN" --port 0` 打开已完成的单个回合。选择请求，逐项对照程序、工具回执和相机画面，无需重启仿真器。各基准的 `$RUN` 路径见[回放指南](docs/guides/replay.md#查看单个回合)。

## 8. 怎么增加一个 benchmark

1. 在 [settings.SUITES](src/roz/settings.py) 登记名称，在 [configs](configs/README.md) 新建基准目录，分别用 `tasks.json`、`run.json`、`tools.json` 声明任务、运行参数和授权工具。
2. 在 [benchmarks](src/roz/benchmarks/README.md) 用 `spec.py` 校验参数，用 `adapter.py` 接入观测和动作。[本体](src/roz/robots/README.md)记录关节和夹爪约定。共用工具放 [tools](src/roz/tools/README.md)，基准专属说明放 [skills](src/roz/skills/README.md)。
3. 在 [scripts](scripts/README.md) 用 `catalog.py` 列出任务与初态，用 `run.py` 执行单题和独立评分。更新[实验说明](docs/benchmarks/README.md)。
4. 按[扩展规范](docs/development/extension-guide.md)完成注册与打包。通过[信息检查](docs/development/information-access.md)和[测试](tests/README.md)后，再跑首题。

## 9. 用 Codex 开发和评测

Roz 是我和 Codex 一起开发的开源项目。也欢迎你用 Codex 玩转 Roz，试着跑通一个示例、回放一次抓取，或给机器人加一个新工具。

在仓库根目录打开 Codex，先让它读 [AGENTS.md](AGENTS.md)。下面的提示词可以直接复制，基准名和任务号按需替换。

**熟悉项目**

> 按 [examples/README.md](examples/README.md) 在 CPU 上跑通入门示例，不调用在线模型。沿一条指令解释观测从哪里来、动作在哪里执行、结果在哪里判定。

**前端可视化回放**

> 在 `~/roz-runs/` 下找到第 4 节最近一次跑完的示例，用 `roz view` 启动[网页回放](#7-前端可视化回放)，把访问地址发给我。选一个回合，结合操作记录和工具回执，说明机器人做了什么、是否完成了任务。只读已有记录，不重新跑仿真。

**开发工具**

> 按 [docs/development/extension-guide.md](docs/development/extension-guide.md) 和 [src/roz/tools/README.md](src/roz/tools/README.md)，给 RoboDojo 加一个只读工具，用两臂实测位姿计算夹爪间距。先查可复用的函数，只在该基准授权。补齐输入输出说明和测试，验证其他基准看不到它。

**检查是否使用了特权信息**

> 对照[信息清单](docs/development/information-access.md)，检查本次改动是否让模型或控制器用到了仿真真值、任务先验或历史轨迹。用相同的相机画面、关节读数和操作请求做两次测试，只在第二次更改仿真器内部的评分。对比工具回执、动作指令和停止时机，列出发现的问题和未覆盖的情况。

**开展评测**

> 按 [docs/benchmarks/robodojo.md](docs/benchmarks/robodojo.md) 的口径和 [scripts/robodojo/README.md](scripts/robodojo/README.md) 的步骤，先检查信息边界、显存和额度。记录提交、模型、预算与初态，在新目录自检后只跑第 1 题。保留录像和回执，报告原生判定、完整耗时和 Token。

**排错和复测**

> 按[失败复核流程](docs/guides/evaluation.md#失败后怎么复核)对照任务原句、录像和动作记录，标出出错的时间点。确认执行有误后，用检查点验证通用修复，再从原初态复测，对比成功情况、耗时和 Token。
