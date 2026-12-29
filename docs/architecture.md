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
  I --> M["Interface.dispatch<br/>分派请求"]
  M -->|"观察、查询或动作"| O["Operations.execute<br/>逐项核对并执行"]
  O --> J["当前基准的处理函数"]
  J --> K["读取传感器或执行动作"]
  K -->|"筛选公开回执和图片"| H
  M -->|"确认结束"| L["宿主结束回合并独立判分"]
  K -.->|"记录动作和判定证据"| L
  classDef publicIO fill:#e4f5ef,stroke:#328577,color:#102c24
  classDef offline fill:#fff2db,stroke:#b77827,color:#482c06
  class G,H,I publicIO
  class L offline
```

图中展示会读取传感器或调用控制器的请求。**实线**串起请求与反馈。**虚线**只用于记录与评分。达到步数或时间上限也可能结束回合。评分结果不能用来提醒模型重试或提前停止。

**权限**决定模型能读取哪些传感器数据、调用哪些工具。**预算**规定每个回合的用时上限，分别限制请求数、操作数和实际控制步数。具体上限见[配置](../configs/README.md)。

| 图中环节 | 输入 | 处理结果 |
|---|---|---|
| 启动回合 | 任务编号和初态 | 启动脚本选题，宿主把仿真环境重置到指定场景 |
| 组装能力 | 工具配置、硬件能力和操作指引 | [`benchmarks.load`](../src/roz/benchmarks/__init__.py) 核对依赖，`adapter.py` 注册可用操作、只读查询和执行上限 |
| 启动会话 | 任务原句、[提示词和工具声明](#提示词和工具声明怎么组装) | `ProductClient` 通过 `observe` 获取首帧和机器人状态，随任务发给模型 |
| 选择操作 | 当前观测和上次操作的反馈 | 模型通过 `robot` 请求测量、执行动作或结束回合 |
| 检查与执行 | 请求参数、权限和剩余预算 | `Policy.handle` 校验请求，[`Interface.dispatch`](#宿主怎样执行请求) 分派操作，宿主回传公开数据和必要的图片 |
| 独立评分 | 动作记录和判定证据 | 宿主按基准规则判分，结果仅供离线复核 |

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

四套基准共用 [Policy](../src/roz/runtime/policy/__init__.py) 管理模型会话。`Policy.run` 启动会话，`Policy.handle` 接收模型请求。适配器用 [Interface](../src/roz/runtime/policy/interface.py) 声明允许的操作和参数格式。权限、参数和预算检查通过后，Roz 把操作逐项交给[当前基准的处理函数](#四套基准分别从哪里进入)（`handler`）。

### BEHAVIOR 如何接入

下文请求编号来自实跑日志。LIBERO-PRO 用 [7e4402d](https://github.com/AlvinAi96/Roz/commit/7e4402d70b84d738eb539f215380a8523ad34395)，另外三套用 [c198b64](https://github.com/AlvinAi96/Roz/commit/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)。同一题重跑时，模型可能选择不同的操作，编号和步数也会变化。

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
    M->>P: 第 5 次，查询像素对应的三维位置
    P->>B: 检查通过，调用 bridge.handle
    B->>B: 从已有观测读取深度
    B-->>P: 三维坐标
    P-->>M: 只返回数值
    M->>P: 第 16 次，闭合左夹爪
    P->>B: 检查通过，调用 bridge.handle
    B->>R: 调用 set_gripper
    R-->>B: 执行结果和新的观测
    B-->>P: 实测开度、步数和图像
    P-->>M: 返回允许公开的反馈
```

### 一次请求会执行多少个控制步

一次 `robot` 调用算一条**请求**，包括宿主为模型准备首帧的 `observe`。一条请求可以只做一项**操作**，也可以用一段程序连续测量、移动手臂和闭合夹爪。

在 BEHAVIOR 中，**一个控制步**就是把一组控制指令交给仿真器执行一次。每调用一次 `env.step(action)`，仿真时间就前进 1/30 秒（30 Hz）。机器人在这一步里可以移动，也可以保持原位。

| 本回合调用序号 | 执行内容 | 新增控制步 | 累计控制步 |
|---|---|---:|---:|
| 1 | 宿主先执行 `observe`，发送头部和双腕画面 | 0 | 0 |
| 2–4 | 调整底盘，接近汽水罐 | 133 | 133 |
| 5 | 用已有画面查询 8 个像素的三维位置 | 0 | 133 |
| 6–15 | 交替测量、移动底盘和调整左臂 | 309 | 442 |
| 16 | 闭合左夹爪 | 40 | 482 |
| 17–18 | 分两次抬起左臂 | 65 | 547 |
| 19 | 模型调用 `finish` 结束回合 | 0 | 547 |

这一回合有 19 次请求、18 项操作。最后一次 `finish` 直接结束会话，没有再调用控制器。

### 第 5 次请求 · 从像素查三维位置

**输入**　模型用 `pixels` 查询头部相机（编号 `0`）画面中的 8 个点，这里只展示第一个点，横坐标为 `332`，纵坐标为 `274`。

```json
{"command":"tool","payload":{"pixels":[[0,332,274]]}}
```

**返回值**　Roz 将该像素对应的可见表面位置换算成里程坐标系中的三维坐标 `(x, y, z)`，单位为米。

```json
{"xyz":[[0.3121,3.565,0.0735]]}
```

坐标原点是机器人出发时的底盘中心，三个正方向依次为前、左、上。[测量函数](../src/roz/benchmarks/behavior/bridge.py) 用已有深度、相机内参和位姿计算表面点，深度无效时返回 `null`。底盘里程由速度指令推算，打滑会引入误差。

### 第 16 次请求为什么用了 40 步

BEHAVIOR 的[夹爪操作](../src/roz/skills/behavior/SKILL.md#操作与检查)预设每次开合持续 40 个控制步。模型只发了一次 `{"left":0}`（闭合左夹爪），控制器在这 40 步里持续把目标开度设为 0。

第 443、444 步的实测开度分别为全开的 85.48% 和 85.35%。夹爪几乎没动，仍计了两步。每个控制步包含 4 个物理步（120 Hz），40 个控制步共推进约 **1.33 秒仿真时间**。这次调用实际耗时约 **5.53 秒**，包括执行动作和准备回执的时间。

### 如何判断是否抓牢

- **模型看执行反馈。** `accepted` 表示动作是否被接受，`executed` 是实际执行的控制步数。夹爪没完全合拢，可能夹住了罐子，也可能受阻。模型还要结合腕部画面和关节读数，看试提时罐子是否跟着夹爪移动。
- **宿主独立评分。** [Recorder.after_step](../scripts/behavior/episode.py) 每步记录动作和读数。第 489 步首次满足“夹住指定物体且相对初始高度抬升至少 5 毫米”。模型没有收到这个判定，随后又执行了 58 步。

### 怎样从一次请求查到每个控制步

以 BEHAVIOR 第 16 次请求“闭合左夹爪”为例。这次闭爪在下面三个文件里分别占 3 行、1 行和 40 行，行号无法一一对应。先按**请求编号**找回执，再按**控制步号**查关节读数。

| 文件 | 记录内容 | 本次闭爪怎么查 |
|---|---|---|
| `policy-events.jsonl` | 收到请求、提交操作、返回结果 | 查 `request=16` 的回执。本次执行了 40 步（`executed=40`），累计 482 步（`step=482`） |
| `commands.jsonl` | 观察和运动指令及其起点 | 闭爪前已执行 `482 − 40 = 442` 步。查 `start=442` 的指令，核对 `program={"left":0}` |
| `steps.jsonl` | 每步的目标、下发值和关节读数 | 从下一步 `step=443` 查到 `step=482`，共 40 条记录 |

第 5 次请求沿用已有画面测量位置，没有执行动作，因此在上表中只有 `policy-events.jsonl` 记录了这次请求。

第 17 和第 18 次请求把左臂末端从约 6.7 厘米抬到 15 厘米，再抬到 34 厘米。要看罐子是否跟着夹爪移动，回放 `rollout.mp4`。独立评分和首次达标步号见 `witness.json`。

如果要试另一条动作，先用 `roz checkpoints --source "$RUN"` 找到动作前的[检查点](../src/roz/runtime/checkpoint/README.md)。仿真宿主在新目录恢复现场，按原有权限和剩余预算执行替换请求。物理存档和调试结果都不进入正式策略。

## 3. 单工具调用与多操作程序执行

在默认的[混合模式](../configs/policy.json)（`hybrid`）下，模型通过 `robot` 发送请求。`command` 指定**怎么执行**，`payload` 给出**具体执行什么**，包括操作参数或程序代码。

以 [RoboDojo 第 031 题](benchmarks/robodojo.md#逐题结果)为例，机器人需要等待传送带上的物体移近。`hold` 让机器人保持当前目标，传送带继续移动。

**单工具调用（`tool`）**　模型在第 4 次请求中调用一次 `hold`，保持 20 个控制步后查看新画面。

```json
{"command":"tool","payload":{"hold":20}}
```

**批量查询（`batch`）**　只需要查询已有观测时，可以一次提交多项只读操作。例如 [RoboTwin 第 042 题](benchmarks/robotwin.md#逐题结果)的第 3 次请求先用 `inspect` 检查物体，再用 `measure` 查询 10 个像素的三维坐标。宿主执行了 2 项操作，没有移动机械臂或返回新图。

**程序执行（`execute`）**　回到传送带任务，第 6 次请求把 5 次 `hold` 写进一段 Python 程序，下面用循环简写。`goal` 说明目标，`code` 是要执行的代码。

```json
{
  "command": "execute",
  "payload": {
    "goal": "观察输送带并准备拦截匹配物体",
    "code": "for i in range(5): result = call({'hold': 20})"
  }
}
```

每次 `call` 执行一项操作。这段程序只需 **1 次 `robot` 请求**，宿主依次执行 **5 次操作**，共推进 **100 个控制步**。如果每次都要看新画面再决定是否继续，就分开请求。

### 宿主怎样执行请求

四套基准共用一条执行路径。一次直调、批量查询里的每一项、程序里的每一次 `call`，都会经过 [`Operations.execute` 中的 `invoke`](../src/roz/runtime/policy/operations.py)。它检查剩余预算、记录操作，再调用处理函数。[受限解释器](../src/roz/runtime/policy/program.py)负责运行模型写的程序，控制器每次只接收一项操作。

```mermaid
flowchart TD
  A["Policy.handle<br/>核对首帧与请求格式"] --> B["Interface.dispatch<br/>调用 Operations.execute"]
  B -->|"tool / observe"| T["取出单项操作"]
  B -->|"batch"| C["先校验整批只读查询"]
  B -->|"execute"| D["隔离解释器运行短程序"]
  T --> E["invoke<br/>检查权限、参数和剩余预算"]
  C -->|"按顺序取一项"| E
  D -->|"每一次 call"| E
  E -->|"允许执行"| F["处理函数执行一项操作<br/>记录步数和公开回执"]
  F -->|"下一项查询或下一次 call"| E
  E -->|"拒绝执行"| H["返回公开结果和必要的图片"]
  F -->|"完成或受阻"| H
  classDef policy fill:#e4f5ef,stroke:#328577,color:#102c24
  classDef control fill:#eaf2ff,stroke:#5980c1,color:#153269
  class A,B,H policy
  class T,C,D,E,F control
```

在传送带任务的日志里查 `request=6`，可以看到编号 9 到 13 的 5 项 `hold` 操作。批量查询和短程序每次最多执行 6 项。[`Operations.execute`](../src/roz/runtime/policy/operations.py) 会把每次操作的公开数值返回给程序。遇到受阻或超限，先把控制权交还模型。

[LIBERO-PRO 第 004 题](benchmarks/libero.md#逐题结果)要把白杯放到盘子上，布丁放到盘子右侧。复核页里找到第 10 次请求，可看到同一段程序做了两件事。第 13 项操作 `plan_motion` 返回路径编号。第 14 项操作 `execute_joint_path` 用这个编号执行了 33 步，返回一张新图。录像中对应 27.70 到 29.35 秒。整题最终通过。

`plan` 只记录计划，不移动机器人。`finish` 请求结束回合。需要控制器收尾时，收尾也按一项操作执行。例如 RoboTwin 第 042 题的第 11 次请求是 `finish`，对应第 12 项操作。是否通过由评测器独立判断。

开发者用 `roz exec` 提交的本地脚本另见[命令行示例](../examples/README.md)，不参与上述模型决策。

### 机械臂运动规划与执行前检查

搬运物体时，**任务规划**决定先抓取、再搬运、最后放下。**运动规划**根据当前关节位置和目标位姿，计算每次移动时机械臂要走的路径。

在 RoboDojo 和 RoboTwin 中，模型可以调用 [`preview`](../src/roz/tools/planning/multi/README.md) 试算 1 至 4 组候选目标。机器人保持原位，整批只计一次工具调用。

- **RoboDojo**　[Motion.preview](../src/roz/benchmarks/robodojo/joint/motion.py) 根据机器人结构和关节限位试算路径。例如 `planned=32`、`prefix_steps=20` 表示全程预计 32 个控制步，预检只覆盖前 20 步。执行时会重新规划。
- **RoboTwin**　[Control.preview](../src/roz/benchmarks/robotwin/control.py) 返回路径点数和可用的夹爪角度，还可结合当前深度图[检查手腕和指尖的路径](../src/roz/benchmarks/robotwin/checks/README.md)。

预检通过表示能算出路径。途中是否有障碍、机械臂能否跟上轨迹，仍要结合画面和执行反馈判断。

### 取了几次图，模型就会看到几次吗

回到上面的传送带任务。每次采集包括头部和双腕三张图。宿主保留最近一次带图的回执，发给模型前检查图片是否重复。

| 调用 | 宿主实际执行 | 这次模型收到的图片 |
|---|---|---|
| 第 2 次 · `tool` | 用已有画面测量对应点 | 0 张，返回数值 |
| 第 4 次 · `tool` | 保持 20 步，采集 1 组 | 3 张 |
| 第 6 次 · `execute` | 连续 5 次各保持 20 步，采集 5 组 | 3 张，取最后一组 |

宿主记录了第 6 次请求采集的 15 张图片。运行短程序时，模型没有在第 20、40、60、80 步之间重新看图做决定。需要留意快速变化的目标时，程序太长可能错过观察时机。

要对照程序和实际动作，可打开本轮的 `policy-events.jsonl`。同一 `request` 下的每个 `submitted` 和 `receipt` 对应一次操作。图片按内容摘要保存在 `policy-frames/`。

## 4. 从模型能力找到代码

### 提示词和工具声明怎么组装

以 BEHAVIOR 的“拿起蓝色汽水罐”为例。[`settings.py`](../src/roz/settings.py) 找到[工具配置](../configs/behavior/tools.json)，[`benchmarks.load`](../src/roz/benchmarks/__init__.py) 对照[适配器](../src/roz/benchmarks/behavior/adapter.py)核对硬件能力、可用操作和技能依赖。

1. **拼接指引**　[`robot_skill`](../src/roz/skills/__init__.py) 读取[通用指引](../src/roz/skills/common/SKILL.md)和 [BEHAVIOR 补充](../src/roz/skills/behavior/SKILL.md)。前者提醒模型试提后看物体是否随夹爪移动，后者说明 `{"left":0}` 表示闭合左夹爪。[`Policy`](../src/roz/runtime/policy/__init__.py) 在这两段指引后依次附上操作清单、检查提示和当前模式的调用格式。
2. **创建 Codex 线程**　[`ProductClient`](../src/roz/agent/provider.py) 为每个回合独立启动 `codex app-server`。它通过 `thread/start` 创建临时线程（`ephemeral=true`），同时发送指引（`baseInstructions`）和 `robot` 工具声明（`dynamicTools`）。声明列出允许的命令，要求每次请求都带 `command` 和 `payload`。
3. **发送首帧**　宿主先调用 `observe`，再通过 `turn/start` 把任务原句 `pick up the blue can of soda`、机器人状态和三张相机图（头部、左腕、右腕）一起发给模型。

后续工具调用和回执都在同一线程内。第 5 次[查像素](#第-5-次请求--从像素查三维位置)只返回坐标，第 16 次[闭爪](#第-16-次请求为什么用了-40-步)后返回实测开度、控制步数和新画面。

四套基准都用这套组装顺序。例如单臂只开放 RGB 时，[适配器](../src/roz/benchmarks/libero/adapter.py) 会在生成操作清单前去掉需要深度的能力。

### 在哪里查看 Codex 会话记录

Roz 使用独立的临时配置目录，回合结束后关闭服务并清理该目录。临时线程不会出现在 ChatGPT 或 Codex App 的会话历史中。

从单个回合的输出目录开始。先在模型记录里读 `visible_messages` 和 `tool_transcript`，再按请求号查逐项执行日志。

| 基准 | 模型记录 | 逐项执行日志 |
|---|---|---|
| [LIBERO-PRO](../scripts/libero/README.md) | `run/private/codex-policy-result.json` | `run/policy-events.jsonl` |
| [RoboTwin](../scripts/robotwin/README.md) | `agent.json` | `policy-events.jsonl` |
| [RoboDojo](../scripts/robodojo/README.md) | `receipt.json` | `policy-events.jsonl` |
| [BEHAVIOR](../scripts/behavior/README.md) | `policy.json` | `policy-events.jsonl` |

四套日志都用 `request` 找一次 `robot` 请求，按 `operation` 把 `submitted` 和 `receipt` 配对。程序中每次实际调用各占一个操作编号。这里的请求数和模型服务的推理请求数分开统计。要试改其中一个动作，用[动作前检查点](../src/roz/runtime/checkpoint/README.md)在新目录中恢复。

### 按功能找代码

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

`Interface.dispatch` 把查询和动作交给 `Operations.execute`，每一项都调用一次 `handler(名称, 参数)`。下面两次闭爪都由模型用 `tool` 发起。两种机器人接收的参数不同。

- [LIBERO-PRO 第 007 题](benchmarks/libero.md#逐题结果)的第 3 次请求用 `{"op":"gripper","command":"close"}` 闭合单臂夹爪。仿真执行 13 步，返回 1 张图。
- [BEHAVIOR 第 001 题](benchmarks/behavior.md#逐题结果)的第 16 次请求用 `{"left":0}` 指定左夹爪。仿真执行 40 步，返回 3 张图。

适配器负责把操作参数交给对应的控制器。即使仿真器在另一个进程里运行，传过去的也是当前这一项操作。短程序始终由共用解释器逐项调用工具。

下表按当前评测配置列出处理函数和每步推进的仿真时间。

| 启动脚本 | 处理函数（`handler`） | 动作执行路径 | 每步仿真时间 |
|---|---|---|---|
| [LIBERO-PRO](../scripts/libero/run.py) | [`Bridge.__call__`](../src/roz/benchmarks/libero/policy.py) | [单项控制](../src/roz/benchmarks/libero/control.py) → [MuJoCo](../src/roz/benchmarks/libero/backend.py) | 50 毫秒（20 Hz） |
| [RoboTwin](../scripts/robotwin/run.py) | [`Episode.handle`](../src/roz/benchmarks/robotwin/episode.py) | [Control](../src/roz/benchmarks/robotwin/control.py) → [RobotPort](../src/roz/benchmarks/robotwin/backend.py) | 随轨迹变化。一次关节指令可跨多个物理步，物理频率为 250 Hz |
| [RoboDojo](../scripts/robodojo/run.py) | [`Planner._handle`](../src/roz/benchmarks/robodojo/joint/planner.py) | [仿真循环](../src/roz/benchmarks/robodojo/joint/deploy.py) → [Motion.execute](../src/roz/benchmarks/robodojo/joint/motion.py) | 40 毫秒（25 Hz） |
| [BEHAVIOR](../scripts/behavior/run.py) | [`Bridge.handle`](../src/roz/benchmarks/behavior/bridge.py) | [Adapter](../src/roz/benchmarks/behavior/backend.py)，手臂规划用 [ArmPlanner](../src/roz/benchmarks/behavior/planner.py) | 约 33.3 毫秒（30 Hz） |

### 其余模块什么时候用

- [agent](../src/roz/agent/README.md) 对接模型服务。[runtime](../src/roz/runtime/README.md) 接收请求、核对预算、安排执行。主命令从 [cli.py](../src/roz/cli.py) 进入。
- [envs](../src/roz/envs/README.md) 为桌面示例、Robosuite 和 LIBERO-PRO 创建环境。[eval](../src/roz/eval/README.md) 为 `roz evaluate` 固定初态、调度回合和汇总结果。每套基准怎样启动仿真，见[启动脚本](../scripts/README.md)。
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
# 列出 BEHAVIOR 默认清单。本次评测对应编号 01–10。
python -m scripts.benchmarks behavior
# 检查各套基准能否拦截未授权的工具调用。
PYTHONPATH=src:tests:. python -m unittest benchmarks.test_tool_permissions
```

清单首行的 `behavior  50` 表示可运行的回合数。[本次评测](benchmarks/behavior.md#评测方法)只取前 10 回合。汽水罐和收音机交替执行，各跑实例 1–5。

先在配置输出里找 `pixels`，再从 [adapter.py](../src/roz/benchmarks/behavior/adapter.py) 的 `SUPPORTED` 追到 [bridge.py](../src/roz/benchmarks/behavior/bridge.py) 的 `measure`。想练习调试，可以在[独立环境](../tests/native/README.md)给 `pixels` 下断点，再跑 `native.behavior_protocol.Tests.test_pixels`。要检查相机是否依赖仿真坐标，运行[三路相机测试](../tests/benchmarks/test_behavior_fk.py)里的 `test_pixel_queries_follow_depth_and_odometry`。

改完后按[信息边界](development/information-access.md)复核，特别检查内部函数和程序回执。新能力应能说明真实机器人如何取得每个输入，评分与复核证据只能留在宿主侧。
