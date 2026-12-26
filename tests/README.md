# 测试

在仓库根目录运行。先按[安装说明](../docs/installation.md)准备环境。默认命令不启动在线评测。

```bash
export PYTHONPATH="$PWD/src:$PWD"
python -m unittest discover -s tests -v
node --test tests/test_playback.cjs tests/test_timeline.cjs
python -m roz.benchmarks
```

## 按改动选择测试

| 改动 | 先看 |
|---|---|
| 工具注册和输入权限 | [注册](test_profiles_registry.py) · [信息边界](test_evaluation_boundary.py) · [原生传感器](test_native_sensor_boundary.py) |
| 混合策略和检查 | [工具与短程序](test_hybrid.py) · [检查清单](test_checks.py) · [检查点](test_failure_replay.py) |
| 任务清单与回放 | [基准清单](test_benchmark_inventory.py) · [RoboTwin](test_robotwin_release.py) |
| 仿真中断 | [RoboDojo 中断](test_robodojo_interruptions.py) · [图像同步](test_robodojo_render_wait.py) |
| 移动双臂 | [关节正解](test_behavior_fk.py) · [BEHAVIOR 协议](../scripts/behavior/test_behavior.py) |

新增能力同时覆盖正常输入、非法输入、跨基准拒绝和中断。改检查声明后运行 `python -m roz.checks --write`，核对[生成页](../src/roz/checks/README.md)。

[合成对照](fixtures/tabletop_reference.py)只用于检查判分和分母。它可以访问夹具内部状态，禁止作为线上策略或基准成绩。

## 原生环境

需要 Robosuite、LIBERO-PRO、SAM 3 和 PyRoki 服务。以下用物理 GPU 0，替换成实际设备和服务地址。

```bash
ROZ_TEST_LIBERO=1 ROZ_TEST_ROBOSUITE=1 \
ROZ_SAM3_SOCKET=/absolute/path/to/sam.sock ROZ_PYROKI_SOCKET=/absolute/path/to/ik.sock \
MUJOCO_GL=egl PYOPENGL_PLATFORM=egl CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 \
__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json \
python -m unittest discover -s tests -v
```

在 [BEHAVIOR 独立环境](../scripts/behavior/reproduce/README.md)加载依赖后执行下面两项。

```bash
ROZ_TEST_BEHAVIOR=1 python -m unittest discover -s tests -p test_behavior_fk.py -v
python scripts/behavior/test_behavior.py -v
```

报告通过、失败和跳过数量。补测同一用例只计一次。在线任务的成功率以[逐题实验记录](../docs/benchmarks/README.md)为准。
