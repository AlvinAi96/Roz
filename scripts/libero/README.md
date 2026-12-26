# LIBERO-PRO 单题评测

## 模块职责

从[固定清单](../../configs/libero/tasks.json)取一个初态。默认只生成计划，加 `--run` 才启动在线模型。

[catalog.py](catalog.py) 核对任务编号、场景和初态。[run.py](run.py) 启动选定回合。

## 运行

先按[安装说明](../../docs/guides/installation.md)准备 LIBERO-PRO、SAM 3、PyRoki 和 Codex CLI。设置 `SAM_PYTHON`、`IK_PYTHON` 和 `SAM_WEIGHTS` 为对应解释器和权重的绝对路径。

```bash
export PYTHONPATH="$PWD/src:$PWD" ROZ_POLICY_MODE=hybrid
python -m scripts.benchmarks libero
python scripts/libero/run.py --case spatial-06-36 --gpu 0 \
  --output "$OUT" --development-root "$DEV" --run
```

`OUT` 是新目录，路径要短，便于建立 Unix 套接字。`DEV` 指向已有开发记录目录，供初态重叠检查使用。计划、实际用量和终局在 `$OUT/batch`，服务日志在 `$OUT`。

## 回放

```bash
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl MUJOCO_EGL_DEVICE_ID=0
python scripts/libero/render.py --plan "$OUT/batch/plan.json" --out "$OUT/video"
```

[render.py](render.py) 用原始动作重放并核对步数、机器人反馈和原生判定，依赖 FFmpeg。[audit_initial_states.py](audit_initial_states.py) 检查初态，[audit_hold.py](audit_hold.py) 分析松爪后的稳定性。诊断结果不计分。
