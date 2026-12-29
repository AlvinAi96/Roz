# BEHAVIOR 复现

## 模块职责

复现[抓取评测](../../../docs/benchmarks/behavior.md)。汽水罐和收音机各跑实例 1–5，共 10 回合。

从 Roz 仓库根目录执行。只看任务计划无需 GPU。

```bash
# 将 BEHAVIOR 复现脚本的路径保存到 RUN，供后续命令使用。
RUN=scripts/behavior/reproduce/run.sh

# 查看默认清单和执行预算。清单列出 50 回合，本次只运行前 10 回合。
bash "$RUN" plan
```

## 安装和自检

需要 Linux、Python 3.12 和开发头文件、Git、uv、C++ 编译器、CUDA 13.0、NVIDIA GPU 及已登录的 Codex CLI。在非系统盘新建本人可写的目录。下例按 RTX 4090 设置，路径需换成实际挂载点。

先阅读 [Isaac Sim 许可](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/common/licenses-isaac-sim.html) 和 [BEHAVIOR 数据许可](https://github.com/StanfordVL/BEHAVIOR-1K/blob/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def/OmniGibson/omnigibson/utils/asset_utils.py#L483-L495)。仅在本人同意许可后设置环境变量，下载时按上游提示确认。

```bash
# 指定数据盘上的工作目录和 CUDA 13.0 工具链路径。
export P=/mnt/data/roz-pickup CUDA_HOME=/usr/local/cuda-13.0
# 创建仅当前用户可访问的工作目录。
mkdir -m 700 -p "$P"

# 选择 GPU 0 和 RTX 4090 的编译目标。首次复现请用未占用的批次名。
export GPU_ID=0 SERIES=repro1 TORCH_CUDA_ARCH_LIST=8.9
# 确认已接受 Isaac Sim 许可，并启用工具与程序混合调用模式。
export OMNI_KIT_ACCEPT_EULA=YES ROZ_POLICY_MODE=hybrid

# 按锁定版本安装 Isaac Sim 和相关依赖，并编译 cuRobo。
bash "$RUN" install
# 下载并核验两个抓取任务所需的场景和机器人资产。
bash "$RUN" data
# 检查评测协议、GPU 依赖和 Codex CLI 是否就绪。
bash "$RUN" check
# 两项都在实例 26 上自检，不调用在线模型，不计入成绩。
bash "$RUN" smoke
```

[run.sh](run.sh) 固定四个上游提交，依赖版本见[版本表](../runtime-versions.txt)，资产清单和校验方式见 [data.py](data.py)。

## 评测

沿用自检时的 `SERIES`。`--max-cases` 是两项合计的回合上限。省略它会运行默认清单的全部 50 回合。`formal` 和可选的 `dev` 都会调用模型。

```bash
# 调用在线模型执行正式清单的第 1 个回合。
bash "$RUN" formal --max-cases 1

# 确认首回合记录完整后，再跑余下 9 回合。
bash "$RUN" formal --max-cases 10

# 核验该系列中已有的正式回合。
bash "$RUN" report
```

首回合结束后，用 `roz view --run "$P/runs/${SERIES:-repro1}/formal/picking_up_trash-01" --port 0` 在[网页](../../../docs/guides/replay.md)中查看底盘移动、手臂动作和工具回执。

## 核对回合数

在 `$P/runs/$SERIES/formal/comparison.json` 中，两项的 `completed` 都应为 5。把两项的 `wins` 相加再除以 10，得到本次抓取成功率。[统计脚本](../protocol.py)保留完整清单的分母，因此只跑 10 回合时 `roz_pct` 为 `null`，没有 `overall` 字段。

续跑会跳过已核验的回合。遇到未完成的目录时，脚本保留现场并停止。见[复核步骤](../README.md#修改后核对)。
