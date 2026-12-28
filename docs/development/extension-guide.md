# 如何新增能力

先判断谁会用这项能力，再决定文件放在哪里。

| 需求 | 写在哪里 | 模型怎样使用 |
|---|---|---|
| 判断何时操作、复查或停止 | [Skill](skill-standard.md) | 读取操作规则 |
| 主动请求测量、规划、动作或验证 | [工具](../../src/roz/tools/README.md) | 从本次声明的操作中选择 |
| 多个工具共用计算 | [内部函数](../../src/roz/functions/README.md) | 由工具调用，模型不能直接访问 |
| 强制检查权限、预算或异常 | [自动检查](check-standard.md) | 宿主在执行点调用，模型不能跳过 |
| 机器人结构、关节顺序或夹爪偏移 | [本体](../../src/roz/robots/README.md) | 由控制器使用 |
| 接入模拟器或任务集 | [基准适配器](../../src/roz/benchmarks/README.md) | 仅启用该基准允许的组合 |

## 目录

```text
configs/
  policy.json                         模式、模型和推理强度
  <基准>/{run,tasks,tools}.json        预算、任务、授权
  examples/*.yaml                     本地会话和固定程序批次示例
src/roz/
  settings.py                         登记基准名称，校验公共配置
  skills/
    common/SKILL.md                   主指引
    <基准>/SKILL.md                   当前环境的补充
  benchmarks/<基准>/
    spec.py                           校验该基准的运行参数
    adapter.py                        能力与参数校验、协议转换
    checkpoint.py                     保存和恢复该仿真器的现场
    checks/                           专属判据
  tools/
    perception/                       获取观测和测量
    planning/                         生成候选和轨迹
    action/                           下发动作
    verification/                     用已有证据核对结果
  robots/                             本体的结构、关节和控制约定
  functions/                          几何、运动学和证据处理
  checks/common/                      通用判据
  runtime/
    policy/                           模型请求、首帧、权限和分发
    checkpoint/                       检查点索引、预算和独立调试入口
    segments/                         程序估步、临时授权和失败段恢复
scripts/<基准>/
  catalog.py                          任务顺序和初态
  run.py                              启动和独立评分
```

工具类别下按臂型放代码。`common` 不依赖臂数，`single` 依赖唯一机械臂，`multi` 涉及选臂或协同。按需建目录。`session` 用于结束等会话指令，交给运行层处理。

## 注册一个工具

1. 选主类别。只算可达性放 `planning`，实际试提放 `action`。依赖平台协议的部分留在对应适配器或宿主。
2. 写清输入、单位、坐标系、输出、副作用、预算和失败回执。先过[信息接入检查](information-access.md)。
3. 对照下表更新实现、参数校验与 `tools.json` 的 `allow`。只有目标基准显式开通，才允许模型选用。目录不会自动注册工具。
4. 核对直接调用、批量查询和程序中的调用。合法请求应返回预期证据，未授权请求不得产生动作。
5. 在[工具目录](../../src/roz/tools/README.md)对应的臂型页补一行，写明用途、输入和输出，并链接源码。同名工具按基准分别写。新建目录时同步上级说明与总表。
6. 补一条成功测试、一条拒绝测试，再检查另外三个基准的声明和运行时拒绝路径。

| 改哪套 | 声明 | 实际执行 |
|---|---|---|
| LIBERO-PRO | [单臂](../../src/roz/benchmarks/libero/README.md) | [目录](../../src/roz/runtime/segments/catalog.py) → [分发](../../src/roz/runtime/segments/robot_api.py) → [程序接口](../../src/roz/runtime/segments/worker.py) |
| RoboTwin | [双臂](../../src/roz/benchmarks/robotwin/README.md) | [Episode.handle](../../src/roz/benchmarks/robotwin/episode.py) |
| RoboDojo | [双臂](../../src/roz/benchmarks/robodojo/README.md) | [策略](../../src/roz/benchmarks/robodojo/joint/planner.py) → [仿真桥](../../src/roz/benchmarks/robodojo/joint/deploy.py) |
| BEHAVIOR | [移动双臂](../../src/roz/benchmarks/behavior/README.md) | [Bridge.handle](../../src/roz/benchmarks/behavior/bridge.py) |

例如新增单臂腕部微调，实现在 `tools/action/single/`，只在 `libero` 开通。双臂同步搬运放 `tools/action/multi/`，每个需要它的基准分别注册。

## 修改内部函数

只有一个调用者时就近维护。多个调用者共享同一输入、坐标约定和失败语义时，再提取到 `functions/<领域>/`。写明参数形状、数据来源、返回值和异常。新增内部函数无需修改模型白名单。

## 新增基准

1. 在 [settings.SUITES](../../src/roz/settings.py) 登记名称，按 [configs](../../configs/README.md) 建立三份配置。已有基准调参直接改配置。
2. 在 `benchmarks/<名称>/spec.py` 校验专属字段，在 `adapter.py` 用 [Interface](../../src/roz/runtime/policy/interface.py) 注册 `profile`、`batch` 和 `control`。核对臂型、工具权限、Skill 和检查规则。
3. 在 [robots](../../src/roz/robots/README.md) 查找已有本体定义。新本体的关节、坐标变换和夹爪约定放在这里，场景与评分留在基准侧。
4. 通过 [Policy.run](../../src/roz/runtime/policy/__init__.py) 进入模型会话。按控制器选择 [逐项操作](../../src/roz/benchmarks/robotwin/adapter.py)或[本地程序段](../../src/roz/benchmarks/libero/adapter.py)。复用 `Interface.dispatch` 和 `handler(名称, 参数)`，宿主独立判分。
5. 在 `scripts/<名称>/catalog.py` 提供 `COUNT` 和 `cases`，用 `run.py` 启动一题。参考 [RoboTwin](../../scripts/robotwin/catalog.py)。清单检查不能依赖仿真器。
6. 接入[检查点](../../src/roz/runtime/checkpoint/README.md)。按操作执行的基准把 `recording` 返回的函数传给 `Policy(before_action=...)`，在本基准的 `checkpoint.py` 实现存档与恢复。按程序段执行的基准复用 `segments`。
7. 增加[隔离测试](../../tests/benchmarks/test_architecture.py)。在原生环境走完观察、操作、复查和判分。另起进程恢复，先重跑原操作，再试一个替换动作。核对画面、机器人反馈和剩余预算。

## 同步更新

| 变更 | 必须同步 |
|---|---|
| 新增或移动练习配置 | 同步[配置说明](../../configs/README.md#本地练习)、[示例命令](../../examples/README.md)、[配置摘要清单](../../src/roz/records/provenance.py)和[安装包文件清单](../../pyproject.toml)，检查 YAML 中的相对路径 |
| 新增核心目录 | 写 README，列用途、入口、示例、失败处理和测试。补上级索引和本页导航 |
| 工具增删或改名 | 所属 README、适配器、权限、[工具指南](../guides/tool-guides.md)、受影响的 Skill 和测试。删除旧导入和过期示例 |
| 内部函数 | 调用方与单元测试。共享边界变化时更新模块 README |
| Skill | 对应 SKILL.md、加载条件和本目录 README。模板变化更新[技能规范](skill-standard.md) |
| 检查 | 输入来源、执行点、配置、测试及[生成清单](../../src/roz/checks/README.md) |
| 基准或评测方法 | [基准索引](../../src/roz/benchmarks/README.md)、[运行入口](../../scripts/README.md)、[实验目录](../benchmarks/README.md)、[测试](../../tests/README.md)与依赖说明 |

## 提交前

```bash
export PYTHONPATH="$PWD/src:$PWD"
python -m roz.benchmarks
python -m roz.checks
python -m scripts.benchmarks
python -m unittest discover -s tests -v
```

修改 RoboDojo 的受控文件时，逐一核对变更后更新 [sensor_policy.json](../../scripts/robodojo/protocol/sensor_policy.json)，再运行 `python scripts/robodojo/run.py check`。改动模型协议时另查[混合策略](policy-standard.md)。
