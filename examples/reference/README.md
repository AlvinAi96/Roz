# 固定对照策略

这里放评测和接口调试的受限程序与可信 Python 适配器。评测宿主按批次配置加载。新手先运行上级目录的首步示例。

- `tabletop_reference.py` 在轻量桌面环境检查程序与评分流程，可读取该夹具的特权信息。
- `libero_tomato.py` 是历史番茄酱目标的特权对照。
- `rgbd_lift.py` 和 `rgbd_manipulation.py` 展示早期传感器接口的固定程序。
- [libero_single_gpu.py](libero_single_gpu.py) 在同一张卡核对 SAM 3、π₀.₅ 和 LIBERO 渲染。使用 `restricted_program`，步数和显存见[复测记录](../../artifacts/development/libero-throughput.md)。

从 [evaluation-tabletop.json](../evaluation-tabletop.json) 看策略路径。批次进程把 `--run` 和 `--case-json` 交给适配器，适配器通过会话提交阶段。所有动作仍由宿主计步。具体运行和验证见[评测说明](../../docs/evaluation.md)。
