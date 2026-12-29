# RoboDojo 双臂评测

## 模块职责

固定 34 个任务，每题一次，seed 和 layout 均为 0。完整规则、结果与局限见[实验记录](../../docs/benchmarks/robodojo.md)。

[catalog.py](catalog.py) 校验任务顺序和指令摘要。[run.py](run.py) 检查版本并运行指定题号。

## 环境

Linux x86_64、Python 3.12.3、Isaac Sim 6.0.0.1、NVIDIA GPU。准备 Git、GNU patch、taskset、uv、hf 和 FFmpeg。资产约 41 GB，另需依赖、缓存和录像空间。

在 Roz 根目录执行。把 `BASE` 换成数据盘上的新目录。GPU 物理编号与渲染编号保持一致，`ROZ_CPUS` 选择允许使用的 CPU。

```bash
# 指定存放 RoboDojo 源码、资产和运行记录的数据盘目录。
BASE=/mnt/data/roz-dojo
# 启用工具与程序混合调用模式，并指定可用的 CPU 核心编号。
export ROZ_POLICY_MODE=hybrid ROZ_CPUS=0-15
# 离线核对任务指令和评测代码的版本摘要。
python3 -B scripts/robodojo/run.py check

# 创建数据盘上的工作目录。
mkdir -p "$BASE"
# 分别设置上游源码、任务资产和本次试跑的目录。
export DOJO="$BASE/RoboDojo" ASSETS="$BASE/data/Assets" WORK="$BASE/trial-01"
# 指定运行 Isaac Sim 的 Python 解释器。
export SIM_PY="$BASE/sim/bin/python"
# 让 CUDA 和渲染器共用物理 GPU 0，进程内通过 cuda:0 访问。
export CUDA_VISIBLE_DEVICES=0 ROZ_RENDER_GPU=0
# 指定负责调度和核验任务的 Python 解释器。
PY="$BASE/protocol/bin/python"
# 将 RoboDojo 评测脚本的路径保存到 RUN。
RUN=scripts/robodojo/run.py

# 将上游 RoboDojo 仓库克隆到源码目录。
git clone https://github.com/RoboDojo-Benchmark/RoboDojo.git "$DOJO"
# 将上游源码固定到本次评测使用的提交。
git -C "$DOJO" checkout --detach d419d611ff7c5541be986c43e63420fa70e792c8
# 初始化子模块并检出该提交指定的版本。
git -C "$DOJO" submodule update --init

# 从指定版本的数据集下载 Assets 目录中的任务资产。
hf download RoboDojo-Benchmark/RoboDojo --repo-type dataset \
  --revision 7289160159f99f9a65d3dc56921b053e14676326 --include 'Assets/*' --local-dir "$BASE/data"
# 逐一核对资产文件的大小和摘要。
python3 -B "$RUN" assets

# 创建独立的评测调度环境。
uv venv --python 3.12.3 "$BASE/protocol"
# 为 Isaac Sim 创建单独的仿真环境。
uv venv --python 3.12.3 "$BASE/sim"
# 按版本清单安装调度和核验任务所需的依赖。
uv pip install --python "$PY" --no-deps -r scripts/robodojo/protocol/protocol.txt
# 从默认软件源和 NVIDIA 软件源安装清单指定的仿真依赖。
uv pip install --python "$SIM_PY" --no-deps --extra-index-url https://pypi.nvidia.com \
  -r scripts/robodojo/protocol/sim.txt
# 检查仿真环境中是否存在缺失或版本冲突的依赖。
uv pip check --python "$SIM_PY"

# 核对两套环境和上游版本，在本次试跑目录中应用兼容补丁。
"$PY" -B "$RUN" prepare
```

核验范围包括 15,018 份资产、两套环境共 221 个包的版本和[上游提交](protocol/revisions.json)。版本清单不包含二进制依赖。

## 自检和运行

仅在本人同意 Isaac Sim 许可后设置 `OMNI_KIT_ACCEPT_EULA=YES`。先运行不计分的 `align_blocks`，检查路径预检不改变帧号和剩余步数，再等待 4 步。正式运行使用已登录的 Codex CLI，需要提前确认额度。

```bash
# 运行不计分的 align_blocks 自检，核对路径预检和等待动作的步数。
"$PY" -B "$RUN" smoke

# 调用在线模型执行正式清单中的第 1 题。
"$PY" -B "$RUN" run --task 1

# 复核已完成回合的动作、录像和判分，显示已核验的题数。
"$PY" -B "$RUN" summary
```

编号 1–34。单题核对后逐步扩大批次。`run --all` 顺序执行，跳过已核验回合。一个 `WORK` 只运行一个进程。`summary` 核对每题回执、动作、折衣物接触缓冲区、三路录像和原生判分。只跑完首题时会显示 `Verified 1 /34` 和 `Incomplete`，全部核验后才报告总成功率。

首题生成 `verified.json` 后，用 `roz view --run "$WORK/runs/arrange_largest_number" --port 0` 在[网页](../../docs/guides/replay.md)中对照双臂操作和三路画面。

## 调试一次动作

用[检查点命令](../../src/roz/runtime/checkpoint/README.md)恢复到动作开始前。[replay.py](replay.py) 只在调试进程中连接本地控制器。保留上面设置的环境变量，使用空闲的 `WORK`，结果写进新的调试目录。

## 排查中断

```bash
# 读取折衣任务的日志和回执，查看中断类型及模型断流次数。
python3 -B scripts/robodojo/incident.py "$WORK/runs/fold_clothes"
```

等动作 360 秒、等观测 180 秒、模型会话 1,800 秒。查看 `host.log`、`policy.log` 和 `interrupted.json`。重连次数单列，不能单凭断流推断终止原因。保留原目录。确需补测时新建 `WORK`，重新运行 `prepare` 和 `smoke`。

## 维护

- [调度](run.py)启动[策略服务](server.py)和[宿主](host.sh)。[执行桥](../../src/roz/benchmarks/robodojo/joint/deploy.py)每段最多 20 步，首次观察和执行动作后取三路新图，零步沿用原画面。
- [双臂规划](../../src/roz/benchmarks/robodojo/joint/README.md)使用 URDF、关节反馈和相机标定。像素测量每次 1–12 组双视角对应点。移除预设桌面碰撞体，保留自碰撞检查。
- 只在仿真子进程关闭 UJITSO。[相机检查](../../src/roz/benchmarks/robodojo/joint/base.py)核对几何流式加载已关闭、帧同步已开启。这里的物理与渲染可能和官方 5.1 环境不同。
- 修改策略、接口或宿主后同步 [sensor_policy.json](protocol/sensor_policy.json)、[检查](../../src/roz/benchmarks/robodojo/checks/README.md)和测试。先运行 `check`，再用新目录自检。
