# BEHAVIOR 抓取评测

## 模块职责

运行并核验两项抓取。**本次共 10 回合**，拿起蓝色汽水罐、拿起红色收音机各 5 回合。每项使用 2026 公开训练实例 1–5，每个实例跑一次。

[安装和运行](reproduce/README.md) · [逐回合结果](../../docs/benchmarks/behavior.md#逐题结果)

## 哪些回合计分

[清单](catalog.py)按实例交替排列，先汽水罐，再收音机。[运行脚本](run.py)用 `formal --max-cases 10` 取前 10 回合。

- **实例 1–5**　计入本次成绩，录像编号为 `001`–`010`。
- **实例 6–25**　仅列在默认清单中，本次未跑。
- **实例 26**　用于自检或开发，不计分。

## 执行和评分

| 环节 | 规则 | 入口 |
|---|---|---|
| 计划 | 固定模型、控制上限、源码和资产摘要 | [protocol.py](protocol.py) |
| 观察 | 先看头部和双腕图，再按像素查询深度，读取本体反馈 | [bridge.py](../../src/roz/benchmarks/behavior/bridge.py) |
| 操作 | 单场景，底盘按已发速度指令积分，机械臂从实测关节位置规划 | [backend.py](../../src/roz/benchmarks/behavior/backend.py) |
| 评分 | 同一控制步夹住指定物体且相对初始高度升高至少 5 mm | [独立判据](episode.py) |

模型最多使用 80 次外层请求、80 次内部操作、6,000 个控制步和 1,800 秒在线时间。宿主为每回合单独启动进程。评分侧的物体位姿、接触与成功标记不能返回策略。

夹爪使用原生 `MultiFingerGripperController` 的 `smooth` 位置模式，两指共用目标。未显式开合时沿用上次指令。核对 `steps.jsonl` 的 `arms`、`applied` 和 `observed`，分别看请求、实际下发和实测反馈。受阻时三者可能不同。

多卡运行时按 PCI 顺序设置 `GPU_ID`。渲染、物理和手臂规划使用同一张卡。设置过 `CUDA_VISIBLE_DEVICES` 时先核对设备编号，避免仿真器与规划器看到不同的卡。

## 修改后核对

在同一版 OmniGibson 环境中，把 `RUN` 设为含 `steps.jsonl` 的回合目录。运行 `python -m roz checkpoints --source "$RUN"`，选动作编号[恢复现场](../../src/roz/runtime/checkpoint/README.md)。调试会沿用当时的底盘里程和关节目标。

1. 按[基准声明](../../src/roz/benchmarks/behavior/README.md)同步适配器、Skill 和计划里的来源文件。
2. 运行 [behavior_protocol.py](../../tests/native/behavior_protocol.py)。切换控制器后重新验证夹爪开合、受阻反馈和判据。
3. 两项自检通过后再开正式回合。缺终局、步数不符或录像损坏时保留目录，查 `host.log`、`policy-events.jsonl` 和 `witness.json`。
