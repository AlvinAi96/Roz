# 按基准选择工具和技能

[混合策略与验证](../../../docs/policy-standard.md)　先检查当前模式允许的命令，再查本基准的操作白名单。

从根目录运行 `PYTHONPATH=src python -m roz.benchmarks`。仅列默认配置，实际可用性还受运行时传感器和服务状态限制。命令不启动评测。

| 配置 | 外层接口 | 首次调用与边界 |
|---|---|---|
| [LIBERO-PRO · Panda 单臂](libero_pro/README.md) | `robot(command, payload)` | observe 传空对象，返回本轮观测。直接请求 gripper 应被拒绝。动作要经受限程序和动作预算。 |
| [RoboTwin · Aloha 双臂](robotwin/README.md) | `robot(command, payload)` | observe 返回头部图像，preview 只检查可达性。用 panda 作为 side 应在下发前拒绝。 |
| [RoboDojo · X5 双臂](robodojo/README.md) | `robot(command, payload)` | 首次 observe 传空对象，接收三路图像。传入 base 或重复字段须拒绝。 |
| [BEHAVIOR · R1 Pro 移动双臂](behavior/README.md) | `robot(command, payload)` | 首次 observe 传空对象，返回观测。每次内部调用只允许一个操作，混入 hold 应拒绝。 |

## 自动检查如何隔离

各适配器共享[权限、时限与断流检查](../checks/common/README.md)。LIBERO-PRO、RoboTwin 和 RoboDojo 还声明可计步请求的预检。每个适配器只导入自己的专属判据。检查清单和提示随默认操作过滤。按[检查规范](../../../docs/check-standard.md)维护 profile.json 中的 checks、适配器的 private、sources 和对应执行点。完整操作表见[生成清单](../checks/README.md)。

| 配置入口 | 专属判据及验收样例 |
|---|---|
| [libero_pro](libero_pro/profile.json) | [程序内诊断覆盖](libero_pro/checks/README.md) |
| [robotwin](robotwin/profile.json) | [逐路点跟踪](robotwin/checks/README.md) |
| [robodojo](robodojo/profile.json) | [种子、布局和执行次数](robodojo/checks/README.md) |
| [behavior](behavior/profile.json) | [先观察再操作](behavior/checks/README.md) |

## 新增一个基准

1. 为新包创建 __init__.py、profile.json、adapter.py、SKILL.md 和 README.md。有专属检查时创建 checks/ 和目录 README。在专属入口显式导入适配器。只有离线列表命令枚举目录，在线运行不自动开放其他模块。
2. 在适配器中使用 [load](__init__.py)，声明实际支持的操作、臂名及能力。profile 的 arms 逐项匹配，requires 声明依赖，allow 按类别和臂型选用操作。skill_requires 是补充策略必需的操作。重复、未知、臂数不符或依赖缺失时拒绝加载。
3. 主策略经 robot_skill 加载，拼入本基准补充与清单。模型在允许范围内选操作。配置不能代替命令解析、单位检查和底层控制。新增按钮或字段必须测试实际请求、拒绝路径和回执。JSON 字符串需二次解析。
4. 更新本表、[扩展规范](../../../docs/extension-guide.md)、[信息来源](../../../docs/information-access.md)、打包和版本摘要。检查[测试](../../../tests/README.md)，核对从安装包也能读到当前资源。先做隔离测试，在线评测另行记录。
