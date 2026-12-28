# 局部学习控制器

控制器根据末端位置误差和夹爪目标预测单步动作。支持 tabletop 四维动作和 Robosuite 的七维 OSC_POSE。关节位置控制不适用。仅用于仿真。

## 训练并加载

以下命令使用 `robosuite-lift`，请先按[单臂仿真](installation.md#单臂仿真)的说明安装依赖并配置渲染器。

数据 JSON 包含 `source` 和 `examples`。每条样本提供世界坐标系下的 `error_xyz`（米）、`gripper`（−1 至 1）和完整 `action`。至少 10 条样本，五列特征须满秩。

```bash
# 用准备好的样本训练控制器，将模型保存到 MODEL.json。
roz policy fit --dataset DATA.json --out MODEL.json --id reach-v1 --backend robosuite-lift
# 查看模型支持的仿真环境和训练信息。
roz policy inspect --file MODEL.json
# 启动仿真会话并加载训练好的控制器。
roz host --backend robosuite-lift --run ../learned-host --learned-policy MODEL.json
```

调用 `execute_learned_policy` 时提供从本轮观测得到的目标、夹爪指令、步数和容差。超出训练域返回 `UNKNOWN`。跟踪失败后重新观察和规划。

正式计划用 `learned_policies` 冻结 JSON 模型与摘要。每步核对动作维度、范围与预算，单列本地推理和外部模型开销。[单元测试](../../tests/tools/test_learned.py) · [原生测试](../../tests/native/test_native_learned.py)
