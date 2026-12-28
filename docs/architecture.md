# Roz 技术导读

## 模块职责

Roz 让模型根据相机画面、手臂位置和夹爪开度等信息选择操作，再用执行反馈决定下一步。四套仿真环境共用模型通信和权限检查，各有自己的控制器和评分规则。

第一次看代码，可以从[拿起汽水罐](#2-跟一次抓取)开始。要改具体功能，直接看[修改入口](#5-我要改哪里)。

## 1. 一条指令经过哪些模块

这里把管理每个回合的 Python 进程称为**宿主**。模型看见的是宿主发来的指令、图像和工具回执。宿主还要管理预算、录像和评分，这些数据有各自的用途。

```mermaid
flowchart TD
  A["scripts/ 选题和初态"] --> B["启动当前基准的宿主"]
  C["configs/ 能力清单与配置"] --> D["benchmarks.load<br/>组装本轮能力"]
  E["skills/ 主指引和基准补充"] --> D
  B --> F["Policy.run 启动会话"]
  D --> N["adapter.py 注册 Interface"]
  N --> F
  F --> G["ProductClient<br/>发送指令、首帧和工具声明"]
  G --> H["模型决定下一步"]
  H -->|"robot 请求"| I["Policy.handle<br/>核对权限和预算"]
  I --> M["Interface.dispatch 分派请求"]
  M -->|"查询或动作"| J["当前基准的处理函数调用工具或控制器"]
  J --> K["读取传感器或执行动作"]
  K -->|"筛选公开回执和图片"| H
  M -->|"确认结束"| L["宿主结束回合并独立判分"]
  K -.->|"记录动作和判定证据"| L
  classDef publicIO fill:#e4f5ef,stroke:#328577,color:#102c24
  classDef offline fill:#fff2db,stroke:#b77827,color:#482c06
  class G,H,I publicIO
  class L offline
```

**实线**串起请求与反馈。**虚线**只用于记录与评分。达到步数或时间上限也可能结束回合。评分结果不能用来提醒模型重试或提前停止。

**权限**决定模型能读取哪些传感器数据、调用哪些工具。**预算**规定每个回合的用时上限，并按基准限制工具调用次数、控制步数或程序提交次数。

### 根目录怎么读

| 入口 | 打开后能找到什么 |
|---|---|
| [configs/](../configs/README.md) | 选模型、改预算、查初态、开关已有工具 |
| [scripts/](../scripts/README.md) | 各套基准的启动、自检、正式执行与复核 |
| [src/roz/](../src/roz/README.md) | 给模型的能力、请求处理和控制器实现 |
| [examples/](../examples/README.md) | 不用模型或显卡也能走通的本地示例 |
| [tests/](../tests/README.md) | 单元测试、信息边界、原生仿真测试 |
| [docs/](README.md) | [运行指南](guides/README.md)、[开发规范](development/README.md)、[实验结果](benchmarks/README.md) |

[pyproject.toml](../pyproject.toml) 登记依赖和 `roz` 命令，[MANIFEST.in](../MANIFEST.in) 列出源代码包要带走的文件。开发前先读 [AGENTS.md](../AGENTS.md)。

## 2. 跟一次抓取

四套基准共用 [Policy](../src/roz/runtime/policy/__init__.py) 管理模型会话。`Policy.run` 启动会话，`Policy.handle` 接收模型请求。每套基准通过 `INTERFACE` 声明允许的操作和参数格式。权限、参数和预算检查通过后，Roz 把操作交给[当前基准的处理函数](#四套基准分别从哪里进入)（`handler`）。

### BEHAVIOR 如何接入

以 [BEHAVIOR 第 001 题](benchmarks/behavior.md#逐题结果)“拿起蓝色汽水罐”为例。[episode.py](../scripts/behavior/episode.py) 负责运行 BEHAVIOR 的一个回合。下面从 `main` 和 `policy` 中摘出三处调用，省略了检查点参数。

[adapter.py](../src/roz/benchmarks/behavior/adapter.py) 注册本轮的 `INTERFACE`，负责把模型命令交给控制器。`robot` 是 [backend.py](../src/roz/benchmarks/behavior/backend.py) 中 `Adapter` 的实例，负责向仿真器下发指令、读取相机和关节数据。`rec` 是记录器，`root` 是输出目录。

```python
# Bridge 保存最新观测，按请求读取测量值或调用 robot 执行动作。
bridge = Bridge(robot, rec, root)

# 把 bridge.handle 保存为 session.handler，收到操作请求时再调用。
session = Policy(INTERFACE, bridge.handle, bridge.root)

# 将任务指令和首帧发给模型，在时间预算内持续交互。
info = session.run(client, bridge.robot.metadata.language, timeout=LIMITS["seconds"])
```

下图对比 [Bridge.handle](../src/roz/benchmarks/behavior/bridge.py) 处理测量和动作的两条路径。

```mermaid
sequenceDiagram
    participant M as 模型
    participant P as 会话管理（Policy）
    participant B as 请求处理（Bridge）
    participant R as 仿真接口（Adapter）
    M->>P: 第 6 次，查询像素对应的三维位置
    P->>B: 检查通过，调用 bridge.handle
    B->>B: 从已有观测读取深度
    B-->>P: 三维坐标
    P-->>M: 只返回数值
    M->>P: 第 19 次，闭合左夹爪
    P->>B: 检查通过，调用 bridge.handle
    B->>R: 调用 set_gripper
    R-->>B: 执行结果和新的观测
    B-->>P: 实测开度、步数和图像
    P-->>M: 返回允许公开的反馈
```

### 一次请求会执行多少个控制步

模型每调用一次 `robot` 工具就发出一条**请求**。一条请求可以只做一项**操作**，也可以用一段程序连续测量、移动手臂和闭合夹爪。

在 BEHAVIOR 中，**一个控制步**就是把一组控制指令交给仿真器执行一次。每调用一次 `env.step(action)`，仿真时间就前进 1/30 秒（30 Hz）。机器人在这一步里可以移动，也可以保持原位。

| 本回合调用序号 | 执行内容 | 新增控制步 | 累计控制步 |
|---|---|---:|---:|
| 1 | 宿主先执行 `observe`，发送头部和双腕画面 | 0 | 0 |
| 2–5 | 调整底盘，接近汽水罐 | 148 | 148 |
| 6 | 用已有画面查询 7 个像素的三维位置 | 0 | 148 |
| 7–18 | 交替测量、移动底盘和调整左臂 | 321 | 469 |
| 19 | 闭合左夹爪 | 40 | 509 |
| 20–22 | 抬起左臂并再次测量 | 58 | 567 |
| 23 | 模型调用 `finish` 结束回合 | 0 | 567 |

### 第 6 次请求 · 从像素查三维位置

**输入**　模型用 `pixels` 查询头部相机（编号 `0`）画面中的 7 个点，这里只展示第一个点，横坐标为 `230`，纵坐标为 `269`。

```json
{"command":"tool","payload":{"pixels":[[0,230,269]]}}
```

**返回值**　Roz 将该像素对应的可见表面位置换算成里程坐标系中的三维坐标 `(x, y, z)`，单位为米。

```json
{"xyz":[[0.3276,3.569,0.073]]}
```

坐标原点是机器人出发时的底盘中心，三个正方向依次为前、左、上。[测量函数](../src/roz/benchmarks/behavior/bridge.py) 用已有深度、相机内参和位姿计算表面点，深度无效时返回 `null`。底盘里程由速度指令推算，打滑会引入误差。

### 第 19 次请求为什么用了 40 步

BEHAVIOR 的[夹爪操作](../src/roz/skills/behavior/SKILL.md#操作与检查)预设每次开合持续 40 个控制步。模型只发了一次 `{"left":0}`（闭合左夹爪），控制器在这 40 步里持续把目标开度设为 0。

第 470、471 步的实测开度分别为全开的 86.85% 和 86.83%。夹爪几乎没动，仍计了两步。每个控制步包含 4 个物理步（120 Hz），40 个控制步共推进约 **1.33 秒仿真时间**。这次调用实际耗时约 **5.71 秒**。

### 如何判断是否抓牢

- **模型看执行反馈。** `accepted` 表示动作是否被接受，`executed` 是实际执行的控制步数。夹爪没完全合拢，可能夹住了罐子，也可能受阻。模型还要结合腕部画面和关节读数，看试提时罐子是否跟着夹爪移动。
- **宿主独立评分。** [Recorder.after_step](../scripts/behavior/episode.py) 每步记录动作和读数。第 516 步首次满足“夹住指定物体且相对初始高度抬升至少 5 毫米”。模型没有收到这个判定，随后又执行了 51 步。

### 怎样从一次请求查到每个控制步

以 BEHAVIOR 第 19 次请求“闭合左夹爪”为例。这次闭爪在下面三个文件里分别占 3 行、1 行和 40 行，行号无法一一对应。先按**请求编号**找回执，再按**控制步号**查关节读数。

| 文件 | 记录内容 | 本次闭爪怎么查 |
|---|---|---|
| `policy-events.jsonl` | 收到请求、提交操作、返回结果 | 查 `request=19` 的回执。本次执行了 40 步（`executed=40`），累计 509 步（`step=509`） |
| `commands.jsonl` | 观察和运动指令及其起点 | 闭爪前已执行 `509 − 40 = 469` 步。查 `start=469` 的指令，核对 `program={"left":0}` |
| `steps.jsonl` | 每步的目标、下发值和关节读数 | 从下一步 `step=470` 查到 `step=509`，共 40 条记录 |

第 6 次请求沿用已有画面测量位置，没有执行动作，因此在上表中只有 `policy-events.jsonl` 记录了这次请求。

要看罐子是否跟着夹爪移动，回放 `rollout.mp4`。独立评分和首次达标步号见 `witness.json`。

如果要试另一条动作，先用 `roz checkpoints --source "$RUN"` 找到动作前的[检查点](../src/roz/runtime/checkpoint/README.md)。仿真宿主在新目录恢复现场，按原有权限和剩余预算执行替换请求。物理存档和调试结果都不进入正式策略。

## 3. 单工具调用与多操作程序执行

在默认的[混合模式](../configs/policy.json)（`hybrid`）下，模型通过 `robot` 发送请求。`command` 指定**怎么执行**，`payload` 给出**具体执行什么**，包括操作参数或程序代码。

以 [RoboDojo 第 031 题](benchmarks/robodojo.md#逐题结果)为例，机器人需要等待传送带上的物体移近。`hold` 让机器人保持当前目标，传送带继续移动。

**单工具调用（`tool`）**　模型在第 4 次请求中调用一次 `hold`，保持 20 个控制步后查看新画面。

```json
{"command":"tool","payload":{"hold":20}}
```

**程序执行（`execute`）**　第 5 次请求把 5 次 `hold` 写进一段 Python 程序，下面用循环简写。`goal` 说明目标，`code` 是要执行的代码。

```json
{
  "command": "execute",
  "payload": {
    "goal": "观察传送带并准备拦截匹配物",
    "code": "for i in range(5): result = call({'hold': 20})"
  }
}
```

每次 `call` 执行一项操作。这段程序只需 **1 次模型请求**，宿主依次执行 **5 次操作**，共推进 **100 个控制步**。如果每次都要看新画面再决定是否继续，就分开请求。

### 宿主怎样执行请求

四套基准的 `adapter.py` 都注册一个 [Interface](../src/roz/runtime/policy/interface.py)。它的 `profile` 决定允许哪些操作，`batch` 列出可合并的只读查询，`control` 说明谁执行、怎么算预算。

```mermaid
flowchart TD
  A["Policy.handle<br/>检查首帧、权限和请求格式"] --> B["Interface.dispatch"]
  B --> C{"控制器接收什么"}
  C -->|"逐项操作"| D["Operations.execute"]
  D -->|"tool 或 batch"| E["逐项检查操作和参数"]
  D -->|"短程序中的每次 call"| E
  E --> F["调用当前基准的 handler"]
  C -->|"完整会话命令"| G["由宿主接收请求"]
  G -->|"查询"| H["读取本轮观测"]
  G -->|"动作程序"| I["检查预计步数和临时授权"]
  I --> J["隔离执行，结算实际步数"]
  F --> K["返回公开数据和允许发送的图片"]
  H --> K
  J --> K
  classDef policy fill:#e4f5ef,stroke:#328577,color:#102c24
  classDef isolate fill:#eaf2ff,stroke:#5980c1,color:#153269
  class A,B,K policy
  class D,I,J isolate
```

- **逐项执行**　RoboTwin、RoboDojo 和 BEHAVIOR 使用 [Operations](../src/roz/runtime/policy/operations.py)。例如先测量再闭爪，模型可以只发一次 `execute`，程序中的两次 `call` 分别检查并计数。
- **整段执行**　LIBERO-PRO 用 [SessionTools](../src/roz/benchmarks/libero/adapter.py) 登记本地会话能力。[SegmentHost](../src/roz/benchmarks/libero/policy.py) 收到 `execute` 后，把阶段编号、程序和预计动作数交给[程序段执行器](../src/roz/runtime/segments/README.md)。执行器先核预算，运行结束后撤销临时授权。

这两种方式按控制器支持的输入选择。新接单臂机器人，如果控制器逐项接收操作，也可以用 `Operations`。

[program.run](../src/roz/runtime/policy/program.py) 在隔离进程中启动[受限解释器](../src/roz/runtime/restricted.py)。逐项执行的程序最多调用 6 次 `call`。每次只返回公开 JSON，动作受阻时可以提前停止。宿主保留最近一次带图的回执，发给模型前检查图片是否重复。

### 规划时能知道什么

假设模型想比较两条路线。它可以调用 [`preview`](../src/roz/tools/planning/multi/README.md)，一次给出 1 至 4 组目标。每组从当前关节读数开始试算。机器人保持原位，计一次工具调用。

- **RoboDojo**　[Motion.preview](../src/roz/benchmarks/robodojo/joint/motion.py) 用机器人结构和关节限位求解。若返回 `planned=32`、`prefix_steps=20`，表示预计需要 32 步，只检查了即将下发的前 20 步。发动作时会重算。若腕部零件预计重叠，整段不发。转腕中若夹持中心跟不上本步目标，立即暂停并报告偏差。
- **RoboTwin**　[Control.preview](../src/roz/benchmarks/robotwin/control.py) 返回路点数和可用的夹爪角度。闭爪分步下降时，[下降检查](../src/roz/benchmarks/robotwin/checks/README.md) 用运动前后的两帧深度估算间隙。首步越界就原地停下，后续路点越界时尝试缩短这一步。夹爪保持闭合，模型看新画面再决定是否松手。

这两条预检路径都不在模拟器里试走。挡在路上的物体仍要靠画面判断。在 RoboTwin 中，若容器在接触后移动了，模型可在新图中框选圆形或椭圆形开口，用 [`measure_rim`](../src/roz/tools/perception/common/basket.py) 重测中心和方向。外沿尺寸不能说明里面还剩多少空间。

### 取了几次图，模型就会看到几次吗

回到上面的传送带任务。每次采集都包括头部和两只腕部的图像。

| 调用 | 宿主实际执行 | 这次模型收到的图片 |
|---|---|---|
| 第 2 次 · `tool` | 用已有画面测量对应点 | 0 张，返回数值 |
| 第 4 次 · `tool` | 保持 20 步，采集 1 组 | 3 张 |
| 第 5 次 · `execute` | 连续 5 次各保持 20 步，采集 5 组 | 3 张，取最后一组 |

第 5 次请求的 15 张图片都留在宿主记录里。运行短程序时，模型没有在第 20、40、60、80 步之间重新看图做决定。需要留意快速变化的目标时，程序太长可能错过观察时机。

[LIBERO-PRO 001](benchmarks/libero.md#逐题结果) 抓取时一段程序执行了 6 项操作，只回传一张图。模型随后单独测量一次，接着一段程序又完成 9 项操作。什么时候该停下来重新看图，由本轮证据和执行反馈决定。

## 4. 从模型能力找到代码

### 工具为什么会出现在模型面前

以 [BEHAVIOR 工具配置](../configs/behavior/tools.json) 为例。

1. [settings.py](../src/roz/settings.py) 找到基准配置。[adapter.py](../src/roz/benchmarks/behavior/adapter.py) 声明这套机器人实际支持的操作。
2. [benchmarks.load](../src/roz/benchmarks/__init__.py) 校验机械臂、硬件能力、操作清单和 Skill 依赖。配置写上一个新名字，还需要有对应实现。
3. [robot_skill](../src/roz/skills/__init__.py) 读[通用指引](../src/roz/skills/common/SKILL.md)和[本基准补充](../src/roz/skills/behavior/SKILL.md)。`Profile` 保存指引、操作和检查规则。
4. `Policy.__init__` 组装指引与本轮声明。[ProductClient.run](../src/roz/agent/provider.py) 把首帧和指令发给模型，收到请求后调用 `Policy.handle`。

| 代码放哪里 | 判断方法 |
|---|---|
| [skills](../src/roz/skills/README.md) | 想告诉模型何时看图、复测、停止 |
| [tools](../src/roz/tools/README.md) | 想让模型主动请求感知、规划、操作或检查 |
| [functions](../src/roz/functions/README.md) | 想让多个工具共用坐标换算、运动学或证据计算 |
| [checks](../src/roz/checks/README.md) | 即使模型没请求，宿主也必须执行的权限、预算和异常检查 |
| [robots](../src/roz/robots/README.md) | 机器人自身的坐标系、关节、相机安装或夹爪偏移 |
| [benchmarks](../src/roz/benchmarks/README.md) | 只在某套环境成立的动作格式、传感器接口或判分规则 |

例如 `perception/common` 下的 `pixels` 在 `allow` 和 `skill_requires` 都有登记。只从前者删除它，启动时就会报错，因为补充 Skill 仍依赖这项操作。

工具目录先按用途分，再按 `common`、`single`、`multi` 找共用、单臂和多臂实现。部分操作直接在基准桥接代码里实现。例如 `pixels` 的参数和执行入口在 BEHAVIOR 的 `bridge.py`，工具表给出链接。模型能看到哪些操作以当前声明为准。

### 四套基准分别从哪里进入

`Interface.dispatch` 最终通过 `handler(名称, 参数)` 交付请求。下表按当前评测配置列出处理函数和每步推进的仿真时间。

| 启动脚本 | 处理函数（`handler`） | 动作执行路径 | 每步仿真时间 |
|---|---|---|---|
| [LIBERO-PRO](../scripts/libero/run.py) | [`SegmentHost.__call__`](../src/roz/benchmarks/libero/policy.py) | [本地会话](../src/roz/runtime/session.py) → [仿真后端](../src/roz/benchmarks/libero/backend.py) | 50 毫秒（20 Hz） |
| [RoboTwin](../scripts/robotwin/run.py) | [`Episode.handle`](../src/roz/benchmarks/robotwin/episode.py) | [Control](../src/roz/benchmarks/robotwin/control.py) → [RobotPort](../src/roz/benchmarks/robotwin/backend.py) | 随轨迹变化。一次关节指令可跨多个物理步，物理频率为 250 Hz |
| [RoboDojo](../scripts/robodojo/run.py) | [`Planner._handle`](../src/roz/benchmarks/robodojo/joint/planner.py) | [仿真循环](../src/roz/benchmarks/robodojo/joint/deploy.py) → [Motion.execute](../src/roz/benchmarks/robodojo/joint/motion.py) | 40 毫秒（25 Hz） |
| [BEHAVIOR](../scripts/behavior/run.py) | [`Bridge.handle`](../src/roz/benchmarks/behavior/bridge.py) | [Adapter](../src/roz/benchmarks/behavior/backend.py)，手臂规划用 [ArmPlanner](../src/roz/benchmarks/behavior/planner.py) | 约 33.3 毫秒（30 Hz） |

### 其余模块什么时候用

- [agent](../src/roz/agent/README.md) 对接模型服务。[runtime](../src/roz/runtime/README.md) 接收请求、核对预算、安排执行。主命令从 [cli.py](../src/roz/cli.py) 进入。
- [envs](../src/roz/envs/README.md) 为本地会话提供场景和机器人接口。[eval](../src/roz/eval/README.md) 管理该路径的冻结和批次。三套双臂仿真由各自的启动脚本管理。
- [memory](../src/roz/memory/README.md) 区分本轮记录与历史经验。默认评测不能读取旧题解、轨迹或成功记忆。
- [records](../src/roz/records/README.md) 处理事件、费用和来源记录。[web](../src/roz/web/README.md) 用于查看运行过程。[contracts.py](../src/roz/contracts.py) 定义通用数据类型。

## 5. 我要改哪里

| 想改的内容 | 第一步 |
|---|---|
| 换模型、推理强度或预算 | 看[配置说明](../configs/README.md)，改 `policy.json` 或基准下的 `run.json` |
| 增加一项工具 | 按[扩展清单](development/extension-guide.md)选共用范围，在适配器和 `tools.json` 中授权 |
| 修改提示或动作复查原则 | 先读 [Skill 规范](development/skill-standard.md)，再决定改通用文件还是单套补充 |
| 新增一条强制检查 | 按[检查规范](development/check-standard.md)登记规则和执行位置，测试拒绝后没有动作 |
| 新增基准 | 从[基准目录](../src/roz/benchmarks/README.md)开始，再接配置、任务清单、启动器、评分和测试 |
| 查一次失败 | 看[评测方法](guides/evaluation.md)和[复核脚本](../scripts/review/README.md)，对照指令、回执、录像和独立判定 |

### 先试一个只读操作

在[安装好的环境](guides/installation.md)进入仓库根目录。下面的命令不启动仿真器，也不调用模型。

```bash
# 核对 BEHAVIOR 启用的工具、权限和预算。
roz config behavior
# 列出 BEHAVIOR 的任务和初始场景。
python -m scripts.benchmarks behavior
# 检查各套基准能否拦截未授权的工具调用。
PYTHONPATH=src:tests:. python -m unittest benchmarks.test_tool_permissions
```

默认清单会列出 2 个子目标各 25 个实例。本轮成绩只取前 10 个回合。先在配置输出里找 `pixels`，再从 [adapter.py](../src/roz/benchmarks/behavior/adapter.py) 的 `SUPPORTED` 追到 [bridge.py](../src/roz/benchmarks/behavior/bridge.py) 的 `measure`。想练习调试，可以在[独立环境](../tests/native/README.md)给 `pixels` 下断点，再跑 `native.behavior_protocol.Tests.test_pixels`。要检查相机是否依赖仿真坐标，运行[三路相机测试](../tests/benchmarks/test_behavior_fk.py)里的 `test_pixel_queries_follow_depth_and_odometry`。

改完后按[信息边界](development/information-access.md)复核，特别检查内部函数和程序回执。新能力应能说明真实机器人如何取得每个输入，评分与复核证据只能留在宿主侧。
