# BEHAVIOR 首次观察与单次请求

[注册](../README.md) · [判据](protocol.py) · [桥接器](../../../../../scripts/behavior/bridge.py)

Bridge.handle 先解析 robot 的 goal 和 program。program 是 JSON 字符串。只用当前回合成功取得的观测判断是否已有首帧。观察历史缺失或格式异常时拒绝调用。

- 首次传入 `"{}"`，读取当前观测。后续允许一个操作，例如 `'{"base":[0.05,0,0]}'` 表示按米和弧度给出相对指令，仍须通过参数检查。
- 首次直接发上面的移动请求，返回 OBSERVE_FIRST 和 REJECT_REQUEST。机器人不动，调用计数不增加。先观察，获得首帧后重新决策。
- 一次传入两个操作仍须拒绝。未授权字段返回 ACCESS_DENIED，不回传原始错误或环境实体名。

该接口不提供整段动作步数预估。桥接器在操作前和手臂规划后检查时间，外部执行器负责已接管轨迹。修改后运行 test_checks.py，在 R1 Pro 环境运行 scripts/behavior/test_behavior.py 与 tests/test_behavior_fk.py，并检查 protocol.plan 来源清单。
