# 来源与许可

Roz 使用 [MIT 许可](../../LICENSE)。仿真资产、依赖和权重遵循各自的授权条件。具体版本见[安装说明](../guides/installation.md)和[各基准脚本](../../scripts/README.md)。

| 用途 | 上游项目 |
|---|---|
| 仿真、控制与评分 | [Robosuite](https://github.com/ARISE-Initiative/robosuite)、[MuJoCo](https://github.com/google-deepmind/mujoco)、[LIBERO-PRO 运行版本](https://github.com/uynitsuj/LIBERO-PRO/tree/47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a) |
| 双臂与移动操作 | [RoboTwin](https://github.com/RoboTwin-Platform/RoboTwin)、[RoboDojo](https://github.com/RoboDojo-Benchmark/RoboDojo)、[BEHAVIOR](https://github.com/StanfordVL/BEHAVIOR-1K) |
| 感知与逆解 | [SAM 3](https://github.com/Max-Fu/sam3/tree/6fe87d64a5beb9084923d7a9e002741178635b09)、[PyRoki](https://github.com/chungmin99/pyroki/tree/388e43e1fc0d0ee382968d3dd72970fd62a0450c)、[jaxls](https://github.com/brentyi/jaxls/tree/50a58be88c5ef74532f09e3f55268b4f02c490e3) |
| 在线策略 | [Codex CLI](https://github.com/openai/codex)，单独安装和认证 |

## 设计参考

- 分段执行和工具组合参考 [ORA](https://github.com/fast-rua/ORA#how-it-works) 与 [PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean)。
- 局部执行回执和失败排查参考 [Open-RUA](https://github.com/Open-RUA/uni-robot-agent/blob/main/docs/code-as-policy.md) 与 [ASPIRE](https://github.com/NVlabs/ASPIRE)。Roz 与 ASPIRE 独立维护。
- [Fast-RUA](https://github.com/roboterax/Fast-RUA) 使用后训练模型和本地推理。在线服务的速度对比需分别说明模型和部署条件。
