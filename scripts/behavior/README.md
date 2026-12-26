# BEHAVIOR 抓取评测

只评测拾起蓝色汽水罐和红色收音机。每项使用 2026 公开训练实例 1–25，按实例交替执行。实例 26 留给开发和自检。[安装和运行](reproduce/README.md) · [结果与口径](../../docs/benchmarks/behavior.md)

## 执行和评分

| 环节 | 规则 | 入口 |
|---|---|---|
| 计划 | 固定模型、控制上限、源码和资产摘要 | [protocol.py](protocol.py) |
| 观察 | 先看头部和双腕图，再按像素查询深度，读取本体反馈 | [bridge.py](../../src/roz/benchmarks/behavior/bridge.py) |
| 操作 | 单场景，底盘按已发速度指令积分，机械臂从实测关节位置规划 | [single_env.py](../../src/roz/benchmarks/behavior/single_env.py) |
| 评分 | 同一控制步夹住指定物体且相对初始高度升高至少 5 mm | [独立判据](../../src/roz/benchmarks/behavior/checks/protocol.py) |

模型最多使用 80 次外层请求、80 次内部操作、6,000 个控制步和 1,800 秒在线时间。宿主为每回合单独启动进程。评分侧的物体位姿、接触与成功标记不能返回策略。

夹爪使用原生 `MultiFingerGripperController` 的 `smooth` 位置模式，两指共用目标。未显式开合时沿用上次指令。核对 `steps.jsonl` 的 `arms`、`applied` 和 `observed`，分别看请求、实际下发和实测反馈。受阻时三者可能不同。

## 修改后核对

1. 按[基准声明](../../src/roz/benchmarks/behavior/README.md)同步适配器、Skill 和计划里的来源文件。
2. 运行 [behavior_protocol.py](../../tests/native/behavior_protocol.py)。切换控制器后重新验证夹爪开合、受阻反馈和判据。
3. 两项自检通过后再开正式回合。缺终局、步数不符或录像损坏时保留目录，查 `host.log`、`policy-events.jsonl` 和 `witness.json`。
