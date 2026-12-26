# 模型接入

单臂策略从 [RobotBroker.handle](codex.py) 进入。其他三套基准共用 [ProductClient](provider.py)，各自的适配器决定哪些命令能执行。[混合策略](../../../docs/development/policy-standard.md)

| 改什么 | 改哪里 | 必须核对 |
|---|---|---|
| 模型看到的材料 | [context.py](context.py) · [技能加载](../skills/__init__.py) | 只加载主 Skill 和当前基准补充。过滤内部状态、旧任务和评分 |
| 单臂命令 | [codex.py](codex.py) · [适配器](../benchmarks/libero/adapter.py) | 声明、参数和实际分派一致。动作前确认已有观测 |
| 只读查询 | [queries.py](queries.py) | 每批最多 6 项，逐项校验。任何动作都不能混入 |
| 在线会话 | [provider.py](provider.py) | 固定模型和推理设置，核对工具交付、用量和中断原因 |

## 首帧从哪里来

四套基准共用一次 `observe`。宿主先经原适配器取图，把公开状态和有序图像随任务发出，照常扣预算。查看 `tool_transcript` 的 `origin`，`host` 是首次观察，`model` 是模型选择的调用。

## 看图与查错

`image_channel` 标记图片去向。首帧走 `turn/start`。后续图片通过 `turn/steer` 绑定当前回合，工具只回传公开状态。通道不符或断流时停止，保留已执行的动作记录。只读文字回执无需附图。

### 查一次失败

1. 对比观测编号和目标依据。包装相似时，用同帧候选的局部图和全景确认身份，再调用 `select_target`。
2. 看 `tool_transcript` 的 `delivery` 和宿主回执。缺回复时先核对已执行量，避免重复动作。
3. 核对终态、断流和截止时间。RoboDojo 宿主退出后由 `cancel_event` 取消等待，取消不产生新指令。

策略使用临时配置和已有认证。只继承允许的设置，不载入工作区历史。实际调用越权工具会使回合无效。修改后跑 [test_codex_policy.py](../../../tests/agent/test_codex_policy.py) 和[权限测试](../../../tests/benchmarks/test_evaluation_boundary.py)。
