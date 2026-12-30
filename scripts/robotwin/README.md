# RoboTwin 双臂评测

## 模块职责

启动 Clean 场景，运行双臂任务，回放关节动作并核对原生判分。

[catalog.py](catalog.py) 核对任务名和起始种子。[run.py](run.py) 记录实际采用的种子。

在独立的 RoboTwin 工作目录运行。需要 NVIDIA Vulkan，录制时需要支持 libx264 的 FFmpeg。

## 安装

从 Roz 根目录执行。

```bash
# 记下 Roz 根目录，切换目录后仍可引用仓库中的脚本。
export ROZ_ROOT="$PWD"
# 在用户主目录下创建独立的 RoboTwin 工作目录。
WORK=$(mktemp -d "$HOME/roz-robotwin.XXXXXX")
# 进入新建的工作目录。
cd "$WORK"

# 为 RoboTwin 创建 Python 3.10 虚拟环境。
uv venv --python 3.10 venv
# 在当前终端激活这个虚拟环境。
source venv/bin/activate
# 安装 CPU 版 PyTorch 2.4.1。
uv pip install 'torch==2.4.1+cpu' --index-url https://download.pytorch.org/whl/cpu
# 安装运行 RoboTwin 所需的其余依赖。
uv pip install -r "$ROZ_ROOT/scripts/robotwin/requirements.txt"

# 下载上游 RoboTwin 源码。
git clone https://github.com/RoboTwin-Platform/RoboTwin.git
# 进入 RoboTwin 仓库，准备切换版本并应用补丁。
cd RoboTwin
# 将源码固定到本次评测使用的提交。
git checkout --detach 11702113eb0ef07d57222e2de88770d020b925c5
# 应用补丁，让关节位置控制模式无需提前加载 cuRobo 规划器。
git apply "$ROZ_ROOT/scripts/robotwin/qpos.patch"
# 同时加载 Roz 和 RoboTwin 源码，允许模型混用单次工具调用和短程序。
export PYTHONPATH="$ROZ_ROOT/src:$PWD" ROZ_POLICY_MODE=hybrid
```

从[官方资产库](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main)下载 `embodiments.zip` 和 `objects.zip`，解压到 `assets`。确认存在 `assets/embodiments/aloha-agilex` 和 `assets/objects`。

## 运行

按[可选服务说明](../../docs/guides/installation.md#可选服务)设置 `SAM_PYTHON` 和 `SAM_WEIGHTS` 的绝对路径。以下命令在 RoboTwin 根目录执行。等服务就绪后运行单题，在线调用会消耗额度。

```bash
# 选择 GPU 0，并指定仿真进程连接 SAM 3 的套接字路径。
export CUDA_VISIBLE_DEVICES=0 ROZ_DUAL_SAM3="$WORK/sam3.sock"
# 在后台启动 SAM 3 分割服务，将检测阈值设为 0.35。
"$SAM_PYTHON" -I "$ROZ_ROOT/src/roz/tools/perception/common/sam3_service.py" \
  --weights "$SAM_WEIGHTS" --gpu 0 --threshold 0.35 --socket "$ROZ_DUAL_SAM3" &
# 保存刚启动的服务进程号，供任务结束后关闭服务。
SAM_PID=$!
```

```bash
# 从种子 2 开始，调用在线模型执行双臂抓取滚筒任务并保存结果。
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$WORK/example" --seed 2

# 查看实际使用的种子和任务判定。
cat "$WORK/example/result.json"

# 停止本次启动的 SAM 3 服务。
kill "$SAM_PID"
```

[任务清单](../../configs/robotwin/tasks.json)给出顺序，[运行参数](../../configs/robotwin/run.json)指定默认起始种子。只在初始化抛出 `UnStableError` 时顺延。记录实际种子及所有跳过项。已封存的 PASS 退出码为 0，FAIL 为 1，异常需查看回执。

## 离线复现

用 `roz view --run "$WORK/example" --port 0` 在[网页](../../docs/guides/replay.md)中对照请求、头部画面和工具回执。

想从某个动作开始试改，在同一仿真环境运行 `python -m roz checkpoints --source "$WORK/example"`。选一个编号，按[分段调试](../../src/roz/runtime/checkpoint/README.md)恢复现场。核对整题原始结果用下方命令。

```bash
# 离线重放双臂关节动作，核对终局并将录像保存到 review 目录。
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$WORK/example" --video-dir "$WORK/review"
```

[replay.py](replay.py) 核对封存摘要、动作次序、关节反馈和终局。独立机位只用于回放。省略 `--video-dir` 可只核对动作。[check_ik.py](check_ik.py) 用合成目标单独验证逆解。
