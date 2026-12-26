# BEHAVIOR 复现

## 模块职责

准备 BEHAVIOR 所需的版本和资产，按固定清单自检、运行和核验。

从 Roz 仓库根目录执行。只看任务计划无需 GPU。

```bash
RUN=scripts/behavior/reproduce/run.sh
bash "$RUN" plan
```

## 安装和自检

需要 Linux、Python 3.12 和开发头文件、Git、uv、C++ 编译器、CUDA 13.0、NVIDIA GPU 及已登录的 Codex CLI。在非系统盘新建本人可写的目录。下例按 RTX 4090 设置，路径需换成实际挂载点。

先阅读 [Isaac Sim 许可](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/common/licenses-isaac-sim.html) 和 [BEHAVIOR 数据许可](https://github.com/StanfordVL/BEHAVIOR-1K/blob/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def/OmniGibson/omnigibson/utils/asset_utils.py#L483-L495)。仅在本人同意许可后设置环境变量，下载时按上游提示确认。

```bash
export P=/mnt/data/roz-pickup CUDA_HOME=/usr/local/cuda-13.0
mkdir -m 700 -p "$P"
export GPU_ID=0 SERIES=repro1 TORCH_CUDA_ARCH_LIST=8.9
export OMNI_KIT_ACCEPT_EULA=YES ROZ_POLICY_MODE=hybrid
bash "$RUN" install
bash "$RUN" data
bash "$RUN" check
bash "$RUN" smoke
```

[run.sh](run.sh) 固定四个上游提交，按[版本表](../runtime-versions.txt)安装 Isaac Sim 6.2 及依赖，再构建 cuRobo。[data.py](data.py) 下载并核对资产。`smoke` 检查两个场景的观测、夹爪和规划器，不调用在线模型。

## 评测

`dev` 可选，仅用实例 26。`dev` 和 `formal` 产生模型用量。先核查首题，再逐步增加 `--max-cases`。参数表示累计执行至第几题。

```bash
bash "$RUN" formal --max-cases 1
bash "$RUN" formal --max-cases 2
bash "$RUN" report
```

完整批次共 50 回合。复用同一 `SERIES` 时，已核验回合跳过，未完成目录保留并停止。结果在 `$P/runs/$SERIES/formal`。只在全部回合通过核验后报告总成功率。[评测规则](../README.md)
