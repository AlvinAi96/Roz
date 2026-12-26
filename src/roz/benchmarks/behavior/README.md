# BEHAVIOR · R1 Pro 移动双臂

[混合策略与验证](../../../../docs/development/policy-standard.md)　先检查当前模式允许的命令，再查本基准的操作白名单。

[基准索引](../README.md) · [自动检查与样例](checks/README.md) · [实际执行入口](../../../../scripts/behavior/README.md) · [开发规范](../../../../docs/development/extension-guide.md)

按 [tools.json](../../../../configs/behavior/tools.json) → [adapter.py](adapter.py) → [SKILL.md](../../skills/behavior/SKILL.md) 核对配置、声明和操作约定。外层接口为 `robot(command, payload)`。宿主随任务提供首帧，后续用 `observe` 取图。每次内部调用只允许一个操作，混入 hold 应拒绝。

base、torso、left、right 仅在展示直接回执及程序末次反馈时保留六位小数。核对 Bridge.handle、command 及 protocol.plan 的来源清单。维护夹爪指令时核对固定 harness 的 GRIPPER_STEPS 和开度方向，实测开度无法单独证明抓住。底盘按米和弧度给出相对里程系目标，移动后重新测量。测试需在 R1 Pro 独立环境复查。

控制器须保留物理联动、位置单位和原生判定。核对 [single_env.py](single_env.py) 的 configure_controllers、base_velocity 和 controller_command，再用 smoke 与有上限的 formal 检查。控制器改动不沿用旧成绩。

检查 `bridge.command` 的位姿规划时，用 `Adapter.commanded_opening` 延续本臂的指令目标。模型收到的 opening 始终来自关节实测。回归用例见 `test_arm_motion_keeps_gripper_target_and_measured_start`。

在根目录用 `PYTHONPATH=src python -m roz.benchmarks behavior` 查默认清单。增加操作时同步适配器、配置、调用方及本页示例，检查其他三个基准没有新增权限。验证见[测试说明](../../../../tests/README.md)。
