# BEHAVIOR 复现

## 模块职责

准备 BEHAVIOR 所需的版本和资产，按固定清单自检、运行和核验。

从 Roz 仓库根目录执行。只看任务计划无需 GPU。

```bash
# 将 BEHAVIOR 复现脚本的路径保存到 RUN，供后续命令使用。
RUN=scripts/behavior/reproduce/run.sh

# 查看正式评测的任务顺序、初始种子和执行预算。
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

# 选择 GPU 0，将批次命名为 repro1，并指定 RTX 4090 的编译目标。
export GPU_ID=0 SERIES=repro1 TORCH_CUDA_ARCH_LIST=8.9
# 确认已接受 Isaac Sim 许可，并启用工具与程序混合调用模式。
export OMNI_KIT_ACCEPT_EULA=YES ROZ_POLICY_MODE=hybrid

# 按锁定版本安装 Isaac Sim 和相关依赖，并编译 cuRobo。
bash "$RUN" install
# 下载并核验两个抓取任务所需的场景和机器人资产。
bash "$RUN" data
# 检查评测协议、GPU 依赖和 Codex CLI 是否就绪。
bash "$RUN" check
# 在两个场景中自检观测、夹爪和规划器，无需调用在线模型。
bash "$RUN" smoke
```

[run.sh](run.sh) 固定四个上游提交，依赖版本见[版本表](../runtime-versions.txt)，资产清单和校验方式见 [data.py](data.py)。

## 评测

`dev` 可选，仅用实例 26。`dev` 和 `formal` 产生模型用量。先核查首题，再逐步增加 `--max-cases`。参数表示累计执行至第几题。

```bash
# 调用在线模型执行正式清单的第 1 个回合。
bash "$RUN" formal --max-cases 1

# 核对首题后继续执行到第 2 个回合，跳过已核验的首题。
bash "$RUN" formal --max-cases 2

# 核验当前批次的正式回合并汇总结果。
bash "$RUN" report
```

完整批次共 50 回合。复用同一 `SERIES` 时，已核验回合跳过，未完成目录保留并停止。结果在 `$P/runs/$SERIES/formal`。只在全部回合通过核验后报告总成功率。[评测规则](../README.md)
