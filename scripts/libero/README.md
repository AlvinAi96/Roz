# LIBERO-PRO 单题评测

## 模块职责

从[固定清单](../../configs/libero/tasks.json)取一个初态。默认只生成计划，加 `--run` 才启动在线模型。

[catalog.py](catalog.py) 核对任务编号、场景和初态。[run.py](run.py) 启动选定回合。

## 运行

先按[安装说明](../../docs/guides/installation.md)准备 LIBERO-PRO、SAM 3、PyRoki 和 Codex CLI。设置 `SAM_PYTHON`、`IK_PYTHON` 和 `SAM_WEIGHTS` 为对应解释器和权重的绝对路径。

把 `OUT` 设为新目录，路径要短，便于建立 Unix 套接字。把 `DEV` 设为已有开发记录目录，供初态重叠检查使用。

```bash
# 加载当前分支的 Roz，允许模型混用单次工具调用和短程序。
export PYTHONPATH="$PWD/src:$PWD" ROZ_POLICY_MODE=hybrid

# 按顺序列出 LIBERO-PRO 的任务编号、任务名和初始种子。
python -m scripts.benchmarks libero

# 在 GPU 0 上运行黑碗搬运任务，调用在线模型并保存评测记录。
python scripts/libero/run.py --case spatial-06-36 --gpu 0 \
  --output "$OUT" --development-root "$DEV" --run
```

计划、实际用量和终局在 `$OUT/batch`，服务日志在 `$OUT`。

## 回放

用 `roz view --plan "$OUT/batch/plan.json" --port 0` 在[网页](../../docs/guides/replay.md)中选择回合，点击「按请求回放」查看操作与画面。要生成连续录像，再执行以下命令。

```bash
# 让 MuJoCo 在 GPU 0 上用 EGL 离屏渲染。
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl MUJOCO_EGL_DEVICE_ID=0

# 重放已记录的动作，核对执行结果并将录像写入 video 目录。
python scripts/libero/render.py --plan "$OUT/batch/plan.json" --out "$OUT/video"
```

[render.py](render.py) 通过 FFmpeg 写入初始画面和每个控制步后的画面，每秒 20 帧。1 倍速按仿真时间播放，跳过模型推理和工具计算的等待。片长为 `(控制步数 + 1) / 20` 秒。

回放时会核对步数、机器人反馈和原生判定。[audit_initial_states.py](audit_initial_states.py) 检查初态，[audit_hold.py](audit_hold.py) 分析松爪后的稳定性。诊断结果不计分。
