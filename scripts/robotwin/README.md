# RoboTwin 双臂评测

## 模块职责

启动 Clean 场景，运行双臂任务，回放关节动作并核对原生判分。

[catalog.py](catalog.py) 核对任务名和起始种子。[run.py](run.py) 记录实际采用的种子。

在独立的 RoboTwin 工作目录运行。需要 NVIDIA Vulkan，录制时需要支持 libx264 的 FFmpeg。

## 安装

从 Roz 根目录执行。

```bash
export ROZ_ROOT="$PWD"
WORK=$(mktemp -d "$HOME/roz-robotwin.XXXXXX")
cd "$WORK"
uv venv --python 3.10 venv
source venv/bin/activate
uv pip install 'torch==2.4.1+cpu' --index-url https://download.pytorch.org/whl/cpu
uv pip install -r "$ROZ_ROOT/scripts/robotwin/requirements.txt"
git clone https://github.com/RoboTwin-Platform/RoboTwin.git
cd RoboTwin
git checkout --detach 11702113eb0ef07d57222e2de88770d020b925c5
git apply "$ROZ_ROOT/scripts/robotwin/qpos.patch"
export PYTHONPATH="$ROZ_ROOT/src:$PWD" ROZ_POLICY_MODE=hybrid
```

从[官方资产库](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main)下载 `embodiments.zip` 和 `objects.zip`，解压到 `assets`。确认存在 `assets/embodiments/aloha-agilex` 和 `assets/objects`。

## 运行

按[安装说明](../../docs/guides/installation.md)设置 `SAM_PYTHON` 和 `SAM_WEIGHTS`。以下命令在 RoboTwin 根目录执行。等服务就绪后运行单题，在线调用会消耗额度。

```bash
export CUDA_VISIBLE_DEVICES=0 ROZ_DUAL_SAM3="$WORK/sam3.sock"
"$SAM_PYTHON" -I "$ROZ_ROOT/src/roz/tools/perception/common/sam3_service.py" \
  --weights "$SAM_WEIGHTS" --gpu 0 --threshold 0.35 --socket "$ROZ_DUAL_SAM3" &
SAM_PID=$!
```

```bash
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$WORK/example" --seed 2
cat "$WORK/example/result.json"
kill "$SAM_PID"
```

[任务清单](../../configs/robotwin/tasks.json)给出顺序，[运行参数](../../configs/robotwin/run.json)指定默认起始种子。只在初始化抛出 `UnStableError` 时顺延。记录实际种子及所有跳过项。已封存的 PASS 退出码为 0，FAIL 为 1，异常需查看回执。

## 离线复现

想从某个动作开始试改，在同一仿真环境运行 `python -m roz checkpoints --source "$WORK/example"`。选一个编号，按[分段调试](../../src/roz/runtime/checkpoint/README.md)恢复现场。核对整题原始结果用下方命令。

```bash
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$WORK/example" --video-dir "$WORK/review"
```

[replay.py](replay.py) 核对封存摘要、动作次序、关节反馈和终局。独立机位只用于回放。省略 `--video-dir` 可只核对动作。[check_ik.py](check_ik.py) 用合成目标单独验证逆解。
