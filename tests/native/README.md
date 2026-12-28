# 原生仿真测试

## 模块职责

启动真实依赖，检查相机、运动学、控制、检查点和判分。

未开启对应环境的用例会跳过。运行前请先[启用仿真用例](#启用仿真用例)。

```bash
# 运行本目录下所有以 test_ 开头的原生测试文件。
python -m unittest discover -s tests/native -v

# 单独检查 LIBERO-PRO 的初态索引和初态文件加载限制。
python -m unittest discover -s tests/native -p 'test_libero.py' -v
```

| 文件 | 核对内容 |
|---|---|
| [behavior_protocol.py](behavior_protocol.py) | 核对移动双臂、物理还原和独立判分。替换隐藏字段，检查模型输入和停止条件 |
| [robodojo_wrist.py](robodojo_wrist.py) | 用 X5 装配文件核对末关节转轴、夹持中心和腕部零件干涉 |
| [robotwin_wrist.py](robotwin_wrist.py) | 用 Aloha 装配文件核对双臂后折、滚转和姿态逆解 |
| [test_camera_fk.py](test_camera_fk.py) | 移动机械臂，用编码器核对世界与腕部相机标定 |
| [test_libero.py](test_libero.py) | 校验任务与初态索引，拒绝不安全的初态文件 |
| [test_native_can.py](test_native_can.py) | 在换物场景检查初态和重放一致性 |
| [test_native_capture_resolution.py](test_native_capture_resolution.py) | 变更渲染尺寸，核对跨环境检查点恢复 |
| [test_native_checkpoint.py](test_native_checkpoint.py) | 恢复存档并重放相同控制序列 |
| [test_native_learned.py](test_native_learned.py) | 执行已训练控制器，核对回放和任务终局 |
| [test_native_libero.py](test_native_libero.py) | 恢复 LIBERO 初态，比较 RGB-D 和动作结果 |
| [test_native_motion.py](test_native_motion.py) | 运行逆解、避障、跟踪和重放 |
| [test_native_perception.py](test_native_perception.py) | 经会话抓图，检查 RGB-D 标定与空间测量 |
| [test_native_pose.py](test_native_pose.py) | 恢复预抓取状态，核对姿态重放 |
| [test_native_profiles.py](test_native_profiles.py) | 在不同关节和机器人配置中核对动作定义 |
| [test_native_robot_kinematics.py](test_native_robot_kinematics.py) | 仅用机器人结构验证正解、逆解与路径 |
| [test_native_sensor_boundary.py](test_native_sensor_boundary.py) | 核对传感器权限，从轨迹执行和闭爪前分别恢复 |
| [test_native_unprivileged_modules.py](test_native_unprivileged_modules.py) | 用默认权限运行恢复、感知和已训练控制器 |
| [test_native_visual_feedback.py](test_native_visual_feedback.py) | 在真实仿真中核对空抓与物体随动 |
| [test_sam3_native.py](test_sam3_native.py) | 用真实分割服务核对多实例、漏检与标定 |

## 启用仿真用例

按[安装说明](../../docs/guides/installation.md)准备 Robosuite、LIBERO-PRO、SAM 3 和 PyRoki。以下示例使用物理 GPU 0，两个服务需已启动。[圆柱抓取](../tools/test_cylinder.py)和[选区抓取](../tools/test_region_grasps.py)位于工具测试目录，需要单独运行。

```bash
# 在子 shell 中运行，让下面的环境变量仅对本次测试生效。
(
  # 任一命令失败时停止后续测试。
  set -e
  # 让 Python 能找到 Roz 源码、测试模块和仓库脚本。
  export PYTHONPATH="$PWD/src:$PWD/tests:$PWD"
  # 启用需要 LIBERO-PRO 和 Robosuite 的仿真用例。
  export ROZ_TEST_LIBERO=1 ROZ_TEST_ROBOSUITE=1
  # 指定 SAM 3 分割服务的套接字路径。
  export ROZ_SAM3_SOCKET="$HOME/.local/run/roz/sam3.sock"
  # 指定 PyRoki 逆运动学服务的套接字路径。
  export ROZ_PYROKI_SOCKET="$HOME/.local/run/roz/ik.sock"
  # 让 MuJoCo 在 GPU 0 上用 EGL 离屏渲染。
  export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0
  # 指定 NVIDIA 的 EGL 驱动配置文件。
  export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json

  # 以 tests 为模块根目录运行原生仿真测试。
  python -m unittest discover -s tests/native -t tests -v
  # 补跑工具目录中的圆柱抓取和选区抓取测试。
  python -m unittest -v tools.test_cylinder tools.test_region_grasps
)
```

按 [RoboTwin 安装说明](../../scripts/robotwin/README.md)准备 `WORK` 和机器人资产。在 Roz 根目录执行。

```bash
# 只加载 Aloha 的 URDF 和腕部碰撞网格。
ROBOTWIN_ROOT="$WORK/RoboTwin" PYTHONPATH=src:tests:. "$WORK/venv/bin/python" -B -m unittest -v native.robotwin_wrist
```

按 [RoboDojo 环境说明](../../scripts/robodojo/README.md)设置 `SIM_PY` 和 `ASSETS` 后，单独检查 X5 腕部。不启动仿真器。

```bash
# 通过 X5 装配文件核对腕部转轴、夹持中心和零件间隙。
PYTHONPATH=src:tests:. "$SIM_PY" -B -m unittest -v native.robodojo_wrist
```

激活 [BEHAVIOR 的独立环境](../../scripts/behavior/reproduce/README.md)，保留其依赖路径，再执行以下两项。协议用例单独运行，无需启动模型。

```bash
# 在保留原依赖路径的同时加入 Roz 源码、BEHAVIOR 脚本和测试目录。
export PYTHONPATH="$PWD/src:$PWD/scripts/behavior:$PWD/tests:$PWD:$PYTHONPATH"

# 检查 R1 Pro 的关节正解、底盘里程和深度定位。
ROZ_TEST_BEHAVIOR=1 python -m unittest -v benchmarks.test_behavior_fk

# 独立核验 BEHAVIOR 的评测协议、信息边界和判分逻辑。
python -m unittest -v native.behavior_protocol
```

只查 BEHAVIOR 的信息边界时，运行 `python -m unittest -v native.behavior_protocol.InformationBoundaryTests`。测试会更换目标标识、支撑物提示、规划错误、奖励和成功标记，核对提示、动作和回执。

[返回测试导航](../README.md)
