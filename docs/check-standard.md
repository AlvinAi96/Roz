# 自动检查编写规范

[完整清单](../src/roz/checks/README.md) · [信息接入检查](information-access.md) · [工具和函数](extension-guide.md) · [Skill](skill-standard.md)

## 从哪里改

```text
src/roz/
├── checks/
│   ├── schema.py          Rule、Event、Disposition、Paused
│   ├── registry.py        校验依赖，按操作和阶段筛选
│   ├── common/            权限、步数、时间、模型连接
│   ├── __main__.py        离线生成默认配置清单
│   └── README.md          生成结果
├── benchmarks/<name>/
│   ├── profile.json       checks 列出必须匹配的事件码
│   ├── adapter.py         提供实现、可用输入源与可选诊断
│   ├── checks/            本基准独有的判据和样例
│   └── SKILL.md           操作约定，运行时追加当前规则提示
└── tools/verification/    由模型按需调用的诊断实现
```

先确定谁能在动作发生前阻止它。需要立即生效的判据由宿主、桥接器或控制器直接调用。规则函数只接收当前现场允许使用的数据，返回 `None` 表示本次未触发。缺测、无效输入和未做诊断都不能解释为通过。可选诊断沿用工具注册，内部计算放在函数层。一次读取可产生不同事件，例如预算先判时间，再判步数。共享读数和测试的事件可以放在同一文件。

## 新增检查

以 BEHAVIOR 的首次观察为例。先写下面的记录，再按 [protocol.py](../src/roz/benchmarks/behavior/checks/protocol.py) 接入。文件名用小写下划线，事件码用大写下划线。同码在全部基准只能有一种含义和任务处置。语义变更另起新码，并在目录说明中标记旧记录适用的提交。

```text
名称、事件码、目的
基准、关联工具、触发阶段、现场执行方
输入字段、数据源、类型、单位、缺失时的行为
触发条件、阈值依据、等号归属
任务处置（立即暂停任务 / 不阻塞任务）
当前请求或动作段如何处置、何时允许继续
模型可见字段与下一步、仅宿主留存的证据
正常、边界、异常、缺测四组样例和期望下发次数
注册入口、测试入口、同步文档、旧记录解释
```

可复制的声明和判据如下。已有同名规则直接修改原文件。

```python
from roz.checks.schema import Disposition, Rule

RULE = Rule(
    code="OBSERVE_FIRST", stage="请求前", target="robot.program",
    inputs=("has_observation", "program"),
    criterion="没有观测时请求非空操作", action="REJECT_REQUEST",
    disposition=Disposition.CONTINUE,
    hint="先发送空对象 {} 观察当前画面",
)

def first_observation(has_observation, program):
    if type(has_observation) is not bool or not isinstance(program, dict):
        raise ValueError("无效的观察历史或请求")
    if not has_observation and program:
        return RULE.event()
    return None
```

1. 在基准的 adapter.py 显式导入声明。把规则追加到 `load(private=(RULE,), sources=("has_observation", "program"), ...)` 的对应元组中，在 profile.json 的 checks 增加事件码。保留其他依赖。新增公共项同步 [COMMON 和公共输入源](../src/roz/checks/registry.py) 及受影响配置。配置不能加载任意 Python 路径。
2. `inputs` 是必须具备的输入源名。启动时比对声明，执行时由调用者检查值、单位和时效。检测器依赖特定操作时设 `operations=frozenset({...})`。空集合表示会话范围。用 `PROFILE.checks.active({"move"}, "每个路点后")` 验证选择结果。重名、漏项、未知码或缺少输入源均拦截启动。可选诊断缺实现时从清单移除并提示，不能再写进必需的 skill_requires。
3. 在现场调用函数，例如 Bridge.handle 解析程序后、建立操作前调用首次观察检查。登记本身不会执行控制。拒绝请求须在动作前返回。截断动作段须取消剩余路点并保留已执行记录。立即暂停时禁止新增动作，启动冲突可抛 AccessConflict，回合内用 Paused 或对应宿主的硬预算错误。未核实执行状态时禁止重放。
4. `event.host()` 给宿主保存原始证据。`event.public()` 只返回 code、action、next 和 fields 指定的值。暂停事件无公开回执。fields 的值必须在调用点审查，禁止嵌入原始异常、原生评分或任务真值。Profile.listing 只为当前可用操作追加 hint，手写 Skill 避免重复抄阈值。
5. 任务处置只有“立即暂停任务”和“不阻塞任务”。后者包括拒绝一次请求或停止当前段。两者均不能给出任务成绩。封存后按原生协议独立判分，发现证据冲突时保留原判并暂停发布，交人工复核。

## 改阈值或接入新基准

- 改 RoboTwin 跟踪阈值，从[单位与样例](../src/roz/benchmarks/robotwin/checks/README.md)进入，修改 tracking.py 的 MM、DEG 和边界测试。若新增动作会下发关节命令，同步 RULE.operations，确认也走逐步反馈路径。确认其他三个基准没有跟踪提示。
- 接入基准时先列出传感器、控制能力、授权操作和真实执行点。按[基准索引](../src/roz/benchmarks/README.md)建包，声明公共输入。只有能在派发前得到步数的接口才提供 steps、remaining、reserve。专属项放该基准 checks/。验证权限缩减后的清单、未知操作、缺失输入及其余配置隔离。
- 涉及来源清单时核对 [RoboDojo](../scripts/robodojo/run.py) 的当前策略摘要和 [BEHAVIOR](../scripts/behavior/protocol.py) 的 plan。逐项确认差异后才更新当前摘要，保留历史评测记录。

## 交付检查

在仓库根目录运行。第一个命令只列默认值。第二个命令覆盖生成页。其余命令核对生成结果、模型视图、现场行为和回归。

```bash
export PYTHONPATH=src:.
python -m roz.benchmarks
python -m roz.checks --write
python -m unittest discover -s tests -p 'test_checks.py' -v
python -m unittest discover -s tests -p 'test_dual*.py' -v
python -m unittest discover -s tests -v
python scripts/robodojo/run.py check
```

同一次变更更新声明、配置、现场执行、测试、生成页、所在目录和上级 README。增加公共能力时更新公共目录引用清单，改变模型协议时更新对应 Skill 和[开发入口](extension-guide.md)。在独立环境验证 [BEHAVIOR](../scripts/behavior/README.md)。分别记录测试跳过、接口验证和在线评测。未实跑不得沿用旧成绩。
