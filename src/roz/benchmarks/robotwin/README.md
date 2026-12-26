# RoboTwin · Aloha 双臂

[混合策略与验证](../../../../docs/development/policy-standard.md)　先检查当前模式允许的命令，再查本基准的操作白名单。

[基准索引](../README.md) · [自动检查与样例](checks/README.md) · [实际执行入口](../../../../scripts/robotwin/README.md) · [开发规范](../../../../docs/development/extension-guide.md)

按 [tools.json](../../../../configs/robotwin/tools.json) → [adapter.py](adapter.py) → [SKILL.md](../../skills/robotwin/SKILL.md) 核对配置、声明和操作约定。外层接口为 `robot(command, payload)`。首帧随任务提供，`observe` 可重取头部图像，preview 检查可达性并按手臂报告斜向姿态的 jaw。slope_deg 是开合轴与水平面的夹角，level_yaw_deg 是两指等高的参考偏航角。张爪 move 后按实测姿态复核，目标改变后重新检查。用 panda 作为 side 应在下发前拒绝。

label_masks 表示是否配置分割，operations_left 是剩余内部操作。收到 policy_budget 时同时核对请求余量。优先在当前帧用 inspect 测量。物体换手或转动后重新检查夹持偏移、中心和支撑，再决定何时松开。核对 Episode.handle 的处理分支，确认没有命中错误的动作分支。末端位置以米计，偏航角以度计。复核同一物体的交接与省略一臂时保持。

在根目录用 `PYTHONPATH=src python -m roz.benchmarks robotwin` 查默认清单。增加操作时同步适配器、配置、调用方及本页示例，检查其他三个基准没有新增权限。验证见[测试说明](../../../../tests/README.md)。
