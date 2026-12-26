# 示例程序

| 示例 | 验证什么 |
|---|---|
| [first_step.py](first_step.py) | 读取状态、执行一步、比较步数。运行方式见[首页](../README.md) |
| [can_to_basket.py](can_to_basket.py) | 单臂抓放接口与视觉检查，需要关节控制、SAM 3 和 PyRoki |
| [evaluation-tabletop.json](evaluation-tabletop.json) | 用轻量夹具验证冻结与报告，见[评测说明](../docs/evaluation.md) |
| [learned_probe.py](learned_probe.py) | 在 CPU 上训练小型控制器并检查闭环执行 |
| [sensor_state_probe.py](sensor_state_probe.py) | 用原生仿真核验视觉状态估计 |
| [libero_single_gpu.py](libero_single_gpu.py) | 固定示例，检查单卡运行 SAM 3、VLA 和 MuJoCo 的资源需求 |

示例用于调试，不进入在线模型的输入或正式成绩。
