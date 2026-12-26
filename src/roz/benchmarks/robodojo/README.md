# RoboDojo · X5 双臂

[混合策略与验证](../../../../docs/development/policy-standard.md)　先检查当前模式允许的命令，再查本基准的操作白名单。

[基准索引](../README.md) · [自动检查与样例](checks/README.md) · [实际执行入口](joint/README.md) · [开发规范](../../../../docs/development/extension-guide.md)

按 [tools.json](../../../../configs/robodojo/tools.json) → [adapter.py](adapter.py) → [SKILL.md](../../skills/robodojo/SKILL.md) 核对配置、声明和操作约定。外层接口为 `robot(command, payload)`。宿主随任务提供三路首帧，后续用 `observe` 取图。传入 base 或重复字段须拒绝。

home、state、fingers_m 在直接回执和程序附回的末次状态中只缩短展示的小数位，程序与宿主精度不变。核对 Planner._handle 和 motion.parse。位姿使用米和单位四元数。更新策略摘要前逐项检查 scripts/robodojo/protocol/sensor_policy.json 的差异，执行 python scripts/robodojo/run.py check。勿改历史成绩。

在根目录用 `PYTHONPATH=src python -m roz.benchmarks robodojo` 查默认清单。增加操作时同步适配器、配置、调用方及本页示例，检查其他三个基准没有新增权限。验证见[测试说明](../../../../tests/README.md)。
