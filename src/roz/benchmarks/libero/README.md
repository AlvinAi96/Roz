# LIBERO-PRO · Panda 单臂

[混合策略与验证](../../../../docs/development/policy-standard.md)　先检查当前模式允许的命令，再查本基准的操作白名单。

[基准索引](../README.md) · [自动检查与样例](checks/README.md) · [实际执行入口](../../agent/README.md) · [开发规范](../../../../docs/development/extension-guide.md)

按 [tools.json](../../../../configs/libero/tools.json) → [adapter.py](adapter.py) → [SKILL.md](../../skills/libero/SKILL.md) 核对配置、声明和操作约定。外层接口为 `robot(command, payload)`。observe 传空对象，返回本轮观测。直接请求 gripper 应被拒绝。动作要经受限程序和动作预算。

按模式从 protocol、model_tool 和 instructions 核对同一套参数。单步对照只接受 operation，程序对照不声明外层 tool 与 batch。观察与执行回执的 same_as 只引用同一回复里已提供的标定或状态。

更新 runtime/catalog.py 和 robot_api.py，核对 worker.py 中的签名、queries.py 中的批量子集和适配器 SDK。按条件生成权限。外层 execute 提交程序，程序里的 execute 则映射到 execute_joint_path。

在根目录用 `PYTHONPATH=src python -m roz.benchmarks libero` 查默认清单。增加操作时同步适配器、配置、调用方及本页示例，检查其他三个基准没有新增权限。验证见[测试说明](../../../../tests/README.md)。
