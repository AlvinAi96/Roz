# BEHAVIOR 复核和独立重跑

## 下载与离线复核

仓库访问者可在 Linux 上使用 Python 3.11 或更新版本。下列命令只下载本实验相关文件，目录可自选。若服务端不支持部分克隆，可直接克隆分支。已经有完整分支的读者从最后一条开始。

```bash
git clone --filter=blob:none --no-checkout --single-branch --branch feature/behavior-pickup https://github.com/AlvinAi96/Roz.git Roz-pickup
cd Roz-pickup
git sparse-checkout set scripts/behavior src/roz artifacts/acceptance/behavior-pickup
git checkout feature/behavior-pickup
bash scripts/behavior/reproduce/run.sh verify
```

离线复核只用标准库，无需数据集、GPU、模型或账号。预期输出为 50 个回合、50 个不同视频、39,281 个控制步、汽水罐 25/25、收音机 24/25。用本地浏览器打开 [replay/index.html](../../../artifacts/acceptance/behavior-pickup/replay/index.html)，保留同级目录。GitHub 文件预览不会运行页面脚本。

复核器按执行计划重算来源文件摘要、每个实例对应的结果摘要、视频和判定记录摘要、解压后的逐步记录摘要及步序。它从每个回合的判定重新计算两个任务的成功率和文献差值。它能发现与封存记录不一致的文件，不能独立证明仿真真值或模型服务的身份。原机额外核对了未发布的完整模型回执并解码了每个视频。

## 从头运行

这是另一次有成本的实验。请在独立 Linux 工作目录运行，准备 Python 3.12（含开发头文件）、Git、uv、C++ 编译器、CUDA 13.0 工具链、可用 NVIDIA GPU 和已登录的 Codex CLI。原机使用 RTX 4090、驱动 595.112.07、Codex CLI 0.175.0，需能访问 GPT-6.3 Astra medium。不同显卡应设置相应的 TORCH_CUDA_ARCH_LIST。环境与上游依赖版本见[运行说明](../README.md)。固定程序和初态并不保证在线模型逐步做出相同决策。

P 必须是本人拥有的非系统盘私有目录。将示例中的路径换成实际挂载点及已安装的工具链路径。可用 df -h 检查，建议预留约 200 GB 给安装缓存、压缩包和解压目录。脚本只在当前进程设置环境变量，不安装系统驱动。不要指定已有评测的目录。

```bash
export P=/mnt/data/roz-pickup
mkdir -m 700 -p "$P"
export CUDA_HOME=/usr/local/cuda-13.0
export GPU_ID=0 SERIES=repro1
RUN=scripts/behavior/reproduce/run.sh
bash "$RUN" plan
```

先阅读 [Isaac Sim 许可](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/common/licenses-isaac-sim.html) 和 [BEHAVIOR 数据许可](https://github.com/StanfordVL/BEHAVIOR-1K/blob/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def/OmniGibson/omnigibson/utils/asset_utils.py#L483-L495)。仅在本人同意 Isaac Sim 许可后设置 OMNI_KIT_ACCEPT_EULA。数据安装保留官方交互，使用者须自行确认符合非商业学术研究用途。不要上传数据、密钥或认证配置。

```bash
export OMNI_KIT_ACCEPT_EULA=YES
bash "$RUN" install
bash "$RUN" data
bash "$RUN" check
bash "$RUN" smoke
```

install 单独检出四个固定提交。先按清单安装 Isaac Sim 6.2 和配套包，再从源代码构建 cuRobo。上游声明有版本冲突，完整包清单逐项安装时使用 --no-deps。data 固定下载版本，在官方安装器解压前核验三个压缩包。check 验证版本、设备、账号文件可用性和计划。smoke 只跑两题开发实例 26，检查图像、夹爪、底盘和左右臂。若有异常，保留 host.log 及中断目录排查。

下面的 dev 和 formal 会使用在线模型并产生用量。dev 仅供开发检查。正式实验固定使用实例 1–25，每题 25 回合，串行运行。检查开发回合的记录与视频后再执行 formal。

```bash
bash "$RUN" dev
bash "$RUN" formal
bash "$RUN" report
bash "$RUN" review
```

输出位于 $P/runs/$SERIES 下的 smoke、dev 和 formal。重新执行同一批次时只跳过已复核的完整回合。中断目录不会自动覆盖，失败回合不得挑选重试。review 要求 50 条完整记录，生成本批次的 audit.csv 和 index.html。把 comparison.json 与[原实验结果](../../../artifacts/acceptance/behavior-pickup/comparison.json)对照，分别保留两个批次。

## 验证范围

原实验运行提交为 a1110fe，原机批次为 v5。复现入口后补，保留原始执行文件和摘要。在原机已有环境上验证了数据检查、环境自检、汇总和完整视频复核。新机器从空目录安装及重新调用模型尚未验证。
