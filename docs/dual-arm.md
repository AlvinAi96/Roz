# RoboTwin 双臂运行指南

[50 题成绩与视频](robotwin-clean-50.md) · [任务原句](robotwin-tasks.md) · [工具接口](../src/roz_dual/README.md) · [旧版实验](history/robotwin/README.md)

| 目的 | 输入 | 输出 |
|---|---|---|
| [复现保存的动作](#离线复现) | 实际种子、逐步关节命令 | 动作数、关节误差、原生判定，可选 MP4 |
| [重新在线规划](#在线评测) | 当前相机、任务原句和机器人反馈 | 新会话、逐步回执、用量和原生判定 |

## 准备仿真

在独立 Linux 工作目录准备 NVIDIA Vulkan、Git、uv 和 FFmpeg（录制时需 libx264）。以下命令从 Roz 的 `main` 分支根目录执行。单臂的虚拟环境不参与安装。

```bash
export ROZ_ROOT="$PWD"
WORK=$(mktemp -d "$HOME/roz-robotwin.XXXXXX")
cd "$WORK"
uv venv --python 3.10 venv
source venv/bin/activate
uv pip install 'torch==2.4.1+cpu' --index-url https://download.pytorch.org/whl/cpu
uv pip install -r "$ROZ_ROOT/src/roz_dual/requirements.txt"
git clone https://github.com/RoboTwin-Platform/RoboTwin.git
cd RoboTwin
git checkout --detach 11702113eb0ef07d57222e2de88770d020b925c5
git apply "$ROZ_ROOT/docs/robotwin-qpos.patch"
export PYTHONPATH="$ROZ_ROOT/src:$PWD"
```


从[官方资产库](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main)下载并解压完整的 `embodiments.zip` 和 `objects.zip`，检查 `assets/embodiments/aloha-agilex` 和 `assets/objects`。以下命令均在 RoboTwin 根目录运行。多 GPU 机器按可用设备设置 `CUDA_VISIBLE_DEVICES`，确保 Vulkan 可用。

## 离线复现

### 当前在线记录

在 RoboTwin 根目录使用 `python "$ROZ_ROOT/scripts/replay_robotwin.py" --run "$WORK/example" --video-dir "$WORK/review"`。输入是已封存的 result.json 和 events.jsonl。输出核对实际种子、下发次序、12 个实测关节和终局判定，另存 replay.mp4。省略视频参数可只核对动作。未完成、反馈缺失或已有摘要不符时拒绝启动。早期无摘要的结果单列 sealed_digest=false，只能核对现有记录的自洽性。

在线端口在动作期间屏蔽原生提前退出。回放同样使用 RobotPort，执行完最后一条实际指令才调用 score_final。独立机位仅在离线添加，禁止把回放或评分数据送回策略。回放不增加成绩样本。

### 历史发布包

无需模型、SAM 3 或账号。每题启动独立进程。命令行的数字对应[清单](robotwin-tasks.md)编号，使用记录里的实际种子。FFmpeg 不覆盖已有视频。

```bash
python "$ROZ_ROOT/scripts/replay_robotwin.py" 1
# 也可一次性渲染 50 题
for i in $(seq 1 50); do
  python "$ROZ_ROOT/scripts/replay_robotwin.py" "$i" --video-dir "$WORK/videos" || break
done
```

[每题程序](../artifacts/acceptance/robotwin-clean-50/programs)按执行顺序保存 14 维 qpos（左臂六关节和夹爪，再到右臂）及 12 维实测臂关节反馈。回放只提交 qpos。脚本先验程序 SHA-256，再核对每步反馈（保留五位小数，容差 0.00001 弧度）、步数和原生判定。不符时以非零状态退出。不同物理引擎或资产版本可能导致接触轨迹漂移。回放不能复现模型的等待时间、Token 或逐像素图像。

## 在线评测

需要已登录的 Codex CLI、GPT-6.3 Astra 权限和[独立 SAM 3 环境](installation.md)。填写权重和 Python 的绝对路径。先在同一终端启动服务，看到已就绪再运行任务。模型调用会消耗额度。

```bash
export SAM_PYTHON=/absolute/path/to/sam3-env/bin/python
export SAM_WEIGHTS=/absolute/path/to/sam3.pt
export ROZ_DUAL_SAM3="$WORK/sam3.sock"
codex login status
"$SAM_PYTHON" -I "$ROZ_ROOT/src/roz/tools/sam3_service.py" \
  --weights "$SAM_WEIGHTS" --gpu 0 --threshold 0.35 --socket "$ROZ_DUAL_SAM3" &
SAM_PID=$!
```

```bash
# 单题，输出目录必须不存在
python -m roz_dual grab_roller "$WORK/example" --seed 2
cat "$WORK/example/result.json"

# 可选全套，只从清单读取任务名。每题一个全新会话。
python - "$ROZ_ROOT" "$WORK/online" <<'PYTHON'
import json, pathlib, subprocess, sys
repo, out = map(pathlib.Path, sys.argv[1:])
out.mkdir()
for row in json.loads((repo / "artifacts/acceptance/robotwin-clean-50/results.json").read_text()):
    task = row["task"]
    dest = out / task
    result = subprocess.run([sys.executable, "-m", "roz_dual", task, str(dest), "--seed", "2"])
    verdict = json.loads((dest / "result.json").read_text())["native"]
    print(task, verdict, flush=True)
    if verdict not in ("PASS", "FAIL") or result.returncode != int(verdict == "FAIL"):
        raise SystemExit("运行中断，请检查日志")
PYTHON
# 结束本次启动的 SAM 服务
kill "$SAM_PID"
```

`events.jsonl` 保存工具调用、动作和跟踪反馈，PNG 是策略视角，`agent.json` 保存模型回执，`result.json` 包含用量、耗时、初态与原生判定。只有初始化阶段的 `UnStableError` 会顺延，最多 50 个初态。首个稳定初态只执行一次。模型中断或无动作记 UNKNOWN。在线重测可能因模型、缓存和负载产生不同结果。

## 工程隔离

- 双臂使用 Python 3.10、SAPIEN 和独立的 `roz_dual` 入口。LIBERO-PRO 的 MuJoCo 环境、动作协议和封存记录保持独立。复用模型客户端与 SAM 3 服务，单臂 CLI 不加载双臂仿真依赖。
- 在线策略只接收公开原句、头部 RGB、可见表面测距和机器人反馈。同步预检与跟踪保护见[控制器](../src/roz_dual/control.py)。不读取专家轨迹、旧动作、隐藏物体状态或评分。离线相机仅用于视频。
- [兼容补丁](robotwin-qpos.patch)延迟导入 CuRobo。MPLib 处理关节时间参数化，调用原生 `take_action(qpos)`。上游可能打印 CuRobo 或 PyTorch3D 缺失提示。在线保留 RT 并关闭 OIDN。可用 `python "$ROZ_ROOT/scripts/check_dual_ik.py"` 单独检查运动学。
