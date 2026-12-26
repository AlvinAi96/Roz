# 验证入口

[test_robodojo_interruptions.py](test_robodojo_interruptions.py) 检查无损图片与存档逐字节一致、重看不从磁盘取图、动作后更换三路画面。

[混合策略验收](../docs/policy-standard.md)　[test_hybrid.py](test_hybrid.py) 检查模式隔离、只读批量、反馈分支、中止与回放。改回执时核对首次观察失败、同帧去重、末次本体反馈与同名程序输出的精度、原始记录完整性、异常诊断保留。用 [test_behavior_fk.py](test_behavior_fk.py) 检查改写虚拟关节后底盘速度、相机和末端计算不变。配合 [test_dual.py](test_dual.py) 核对轨迹实际下发次数。

[R1 Pro](../scripts/behavior/README.md)　在独立环境运行 `python -m unittest discover -s scripts/behavior -p test_behavior.py -v`。验证物理联动指令、位置和角度单位、开发与正式样本隔离、固定前缀和证据判定。运行模型前先以 smoke 验证实际控制。

[RoboTwin](../docs/dual-arm.md#离线复现)　test_robotwin_release.py 覆盖旧包、新记录缺失或摘要不符时拒绝启动、原生判分时机。test_hybrid.py 分别验证拒绝消耗外层次数和程序消耗内部次数。test_dual.py 覆盖末端指间轴角度、等高参考、半转对称、预检不下发和实测反馈。

**RoboDojo 运行优化**　在根目录运行 `PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_robodojo*.py' -v`。interruptions 覆盖取消、超时、迟到动作、直接启动与诊断。render_wait 覆盖同步配置、零步复用和超时不重试。test_codex_policy.py 验证代理开关和已排队的模型请求。按[复现说明](../scripts/robodojo/README.md)在全新 WORK 校验补丁，历史结果保持只读。

[自动检查](../src/roz/checks/README.md)　test_checks.py 校验声明、生成页、阈值和可见字段。test_ipc.py、test_codex_policy.py、test_dual.py 和独立的 scripts/behavior/test_behavior.py 验证实际调用。

**扩展入口**　按变更入口添加正例、非法输入与跨基准隔离测试。若新增依赖、环境开关或独立测试命令，同步更新本页及对应模块 README。 见[扩展规范](../docs/extension-guide.md)。

在仓库根目录使用 Roz 的虚拟环境运行 `python -m unittest discover -s tests -v`。测试按模块命名，可用 `python -m unittest tests.test_vla -v` 等命令单独复核。

轻量测试验证工具协议、权限、计数、记录和调度。固定掩码或动作块是输入夹具，只覆盖契约。原生测试读取已安装的 Robosuite 或 LIBERO-PRO，见[安装说明](../docs/installation.md)。需要独立分割或逆解服务时，按测试文件的首部声明设置套接字。未准备依赖时应看到跳过，与原生通过分开记录。

[LIBERO-PRO 在线评测](../README.md#实际跑-libero-pro-benchmark)需要显式启动。单元测试不会自动触发该批次。修改前后可按[离线核验](../artifacts/README.md#离线核验)检查运行指纹及历史证据。网页回放和时间线的测试使用 `node --test tests/test_playback.cjs tests/test_timeline.cjs`。

## 注册与权限

在仓库根目录使用当前源码。以下命令只测协议、默认权限和工具路由。更新权限时也要逐项复核[信息接入检查](../docs/information-access.md)。R1 Pro 另在配好 harness 与 URDF 的环境中运行 test_behavior_fk.py 和 scripts/behavior/test_behavior.py。

```bash
PYTHONPATH=src python -m roz.benchmarks
PYTHONPATH=src python -m unittest discover -s tests -p test_profiles_registry.py -v
PYTHONPATH=src python -m unittest discover -s tests -p test_evaluation_boundary.py -v
```

## 复查与正式评测一致的渲染路径

在 Linux 上使用与评测相同的 NVIDIA EGL 配置，先按[安装说明](../docs/installation.md)准备原生环境、SAM 3 和 PyRoki。以下示例假定两个服务已就绪，按本机修改套接字。命令只影响当前测试进程。

```bash
ROZ_TEST_LIBERO=1 ROZ_TEST_ROBOSUITE=1 \
ROZ_SAM3_SOCKET=/absolute/path/to/sam.sock ROZ_PYROKI_SOCKET=/absolute/path/to/ik.sock \
MUJOCO_GL=egl PYOPENGL_PLATFORM=egl CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 \
__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json \
.venv/bin/python -m unittest discover -s tests -v
```

渲染后端会影响分割。2026-12-18 在同一台机器上用相同的 SAM 3 服务、阈值 0.5、`libero-swap-can` 初态 0 和 512 像素图像复查，两个后端的主视图均检出一个候选。腕部视图使用 `can` 时，EGL 检出一个，OSMesa 检出两个，额外候选分数为 0.50390625。因此 [双视角测试](test_cylinder.py) 在 OSMesa 下未通过唯一性断言。该差异发生在执行动作之前。复查时记录渲染后端、相机和候选分数，保留失败回执。这个调试场景不计入 40 题成绩。
