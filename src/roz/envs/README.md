# 仿真环境

## 传感器与标定

LIBERO-PRO 在独立的机器人 MJCF 模型中写入关节编码器读数，用正运动学计算末端和腕部相机位姿。固定相机读取安装标定。默认观测不组装物体坐标、目标区域、奖励或成功信号。私有裁判在封存后读取场景。可用 `ROZ_TEST_LIBERO=1 python -m unittest discover -s tests -p test_camera_fk.py` 对照移动前后的相机与末端。测试中的原生位姿只用于校验。

R1 Pro 和 X5 使用 [hardware_fk.py](../hardware_fk.py) 解析 URDF，依赖 NumPy 和 SciPy。缺少编码器、关节轴或安装信息时停止，不回退到场景位姿。

将不同任务转换为统一观测、动作、状态保存与原生检查接口。

## 设计思路

先查轻量注册表，按需导入仿真器。原生环境在固定线程里创建、渲染和释放，避免跨线程调用图形上下文。仿真器内部观测包含私有字段，必须由宿主裁剪。

## 阅读顺序

从 create_backend 进入对应适配器，依次读 observe、step、snapshot 和 restore。

- [base.py](base.py) 约定 Backend 方法与返回类型。
- [registry.py](registry.py) 登记任务、机器人和控制器组合。
- [__init__.py](__init__.py) 按名称构造环境。
- [threaded.py](threaded.py) 保证操作在环境所属线程执行。
- [libero_pro.py](libero_pro.py) 读取基准初态和任务文件。
- [robosuite.py](robosuite.py) 处理渲染、控制器和仿真快照。
- [tabletop.py](tabletop.py) 提供无需物理引擎的接口示例。

## 接口与调用

`catalog()` 只返回配置列表。`create_backend("tabletop", seed=1, horizon=100)` 返回一个环境，传给 Runtime，结束时在 finally 中调用 `backend.close()`。LIBERO 的 seed 对应官方初态索引，超出范围直接拒绝。

在 LIBERO 和 Robosuite 中，`step()` 推进控制并返回当前反馈。需要图像时，`capture_rgbd(camera, resolution)` 在环境线程渲染当前姿态的指定相机，返回 RGB、米制深度、标定和仿真时间。`frame()` 使用同一取图入口输出主相机 PNG。

障碍图用独立的机械臂外形和编码器复核相机深度是否击中机器人。对计入测距误差与像素偏移后仍在外形包围盒外的点，可跳过射线查询。候选范围内的点仍按原射线和深度误差核对。

## 依赖方向

运行层通过 Backend 调用适配器。环境不依赖在线模型。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期无需启动仿真即可查看配置，非法机器人组合被拒绝。

```bash
python -m unittest discover -s tests -p 'test_profiles.py' -v
```

### 核对方案中的罐头任务

`libero-swap-can` 读取 LIBERO-PRO 的 `libero_object_swap` 任务 0。
`libero-alphabet-soup` 属于另一个套件。两者使用不同的场景文件。
按[安装说明](../../../docs/installation.md)准备原生依赖后，在具有 NVIDIA EGL 的机器上执行以下命令。

```bash
__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json \
CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 MUJOCO_GL=egl PYOPENGL_PLATFORM=egl \
ROZ_TEST_LIBERO=1 python -m unittest discover -s tests -p test_native_can.py -v
```

[用例](../../../tests/test_native_can.py)从初态 0 读取两路 RGB-D，等待 10 步，存档后两次执行同样的 5 步动作。
检查逐步积分状态、夹爪和控制器差值，累计账单应为 20 步。没有执行抓放，封存后原生判定应为 FAIL。

### 同一初态的两种控制方式

`libero-swap-can` 使用原生 OSC_POSE，动作是 6 个末端增量和 1 个夹爪指令。`libero-swap-can-joint` 使用 JOINT_POSITION，动作是 7 个关节增量和 1 个夹爪指令。两者都按每次环境推进计步。

[arm_chain.py](arm_chain.py) 从独立机器人的关节和末端沿父链提取零位变换，按编码器顺序输出轴向、偏移、限位与末端固定变换。求解服务不接收场景 XML。关节类型、数量或顺序不符时拒绝求解。

启动两个[独立服务](../../../docs/installation.md)后，在已配置原生环境的终端执行以下命令。

```bash
export ROZ_PYROKI_SOCKET="$HOME/.local/run/roz/ik.sock"
export ROZ_SAM3_SOCKET="$HOME/.local/run/roz/sam3.sock"
ROZ_TEST_LIBERO=1 python -m unittest discover -s tests -p test_native_pose.py -v
```

预期不可达目标不生成轨迹。接近后位置误差不超过 3 毫米，恢复后重放 5 步，逐步最大差值不超过 10⁻¹⁰，累计扣费 10 步。此处未执行抓取。

检查点的 `model_sha256` 从当前仿真模型的 MuJoCo 二进制（MJB）计算，积分状态和控制器状态另外核对。不要用进程最近编译的 XML 标识环境，规划器也会编译自己的机械臂。旧 XML 摘要与新版本不同，旧存档只在原版本复核。
