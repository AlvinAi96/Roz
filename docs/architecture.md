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
  D --> F
  F --> G["ProductClient<br/>发送指令、首帧和工具声明"]
  G --> H["模型决定下一步"]
  H -->|"robot 请求"| I["Policy.handle<br/>核对权限和预算"]
  I -->|"查询或动作"| J["适配器调用工具或控制器"]
  J --> K["读取传感器或执行动作"]
  K -->|"筛选公开回执和图片"| H
  I -->|"确认结束"| L["宿主结束回合并独立判分"]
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

以 [BEHAVIOR 第 001 题](benchmarks/behavior.md#逐题结果)为例，指令是 `pick up the blue can of soda`。这是一个移动抓取子目标。模型要找目标、驱动底盘接近、测位置、选一只手抓取并抬升。

### 从调用处开始

打开 [episode.py](../scripts/behavior/episode.py)，找到 `main` 和 `policy`。下面摘出两处调用，方便你在源码里搜索。

```python
bridge = Bridge(robot, rec, root)
session = Policy(INTERFACE, bridge.handle, bridge.root)
info = session.run(client, bridge.robot.metadata.language, timeout=LIMITS["seconds"])
```

- `robot` 是 [Adapter](../src/roz/benchmarks/behavior/backend.py) 的实例。脚本将它导入为 `BehaviorAdapter`，连接 R1 Pro 和模拟器。`rec` 是记录器，`root` 是本回合的输出目录。
- `bridge` 是 [Bridge](../src/roz/benchmarks/behavior/bridge.py) 的实例。它保存上一次观测 `self.obs`，把测量和动作分开处理。
- `INTERFACE` 来自 [adapter.py](../src/roz/benchmarks/behavior/adapter.py)，规定本轮能接哪些操作、怎样解释参数以及何时停止一段程序。
- `session` 是 [Policy](../src/roz/runtime/policy/__init__.py) 的实例。构造函数把 `bridge.handle` 存入 `self.handler`。以后调用这个函数，里面的 `self` 仍指向原来的 `bridge`。

### 读一次真实回合

| 外层调用号 | 发生了什么 |
|---|---|
| 1 | 宿主先执行 `observe`，随指令送出头部、左腕、右腕三张图 |
| 2–5 | 模型调整底盘，每次执行后看新图，累计到第 148 个控制步 |
| 6 | 调用 `pixels` 查询深度。沿用已有图像，没有运动，也没有新图片 |
| 7–18 | 交替移动、测量和调整左臂，累计到第 469 步 |
| 19 | 闭合左夹爪，执行 40 步，到第 509 步 |
| 20–22 | 移动左臂并再次测量，累计到第 567 步 |
| 23 | 模型调用 `finish`，结束本轮 |

一次请求、一次内部操作和一个控制步是三个计数。闭爪在这里占一次请求和一次操作，底层连续控制 40 步。记录器在第 516 步首次测到目标被夹住且抬高至少 5 毫米，模型没有收到这个信号。

### 读懂一次测量的输入和返回值

第 6 次请求节选如下，只保留第一个像素及其对应结果。数值仅用于读日志。

```json
{"command":"tool","payload":{"pixels":[[0,230,269]]}}
```

```json
{"xyz":[[0.3276,3.569,0.073]]}
```

`0` 代表头部相机，后两项是像素横纵坐标。[measure 和 pixels](../src/roz/benchmarks/behavior/bridge.py) 先查该像素的深度，再用相机内参算视线方向，最后换算到本回合的里程坐标系，单位为米。深度无效时该项为 `null`。测到的是可见表面，物体中心仍需估计。

下面对比本回合第 6 和第 19 次请求。中间的操作从略。

```mermaid
sequenceDiagram
    participant M as 模型
    participant P as Policy
    participant B as Bridge
    participant R as 相机和控制器
    M->>P: 第 6 次，tool 查像素
    P->>B: 核对后调用 handle
    B->>B: measure 读取 self.obs
    B-->>P: xyz 数值
    P-->>M: 只返回测量结果
    M->>P: 第 19 次，tool 闭合左夹爪
    P->>B: 检查参数、权限和预算
    B->>R: 执行动作
    R-->>B: 当前观测和执行反馈
    B->>B: 更新 self.obs
    B-->>P: 实测开度、位姿、步数和图像
    P-->>M: 公开回执和允许发送的图片
```

跟着代码读这两个分支。

1. [Interface.dispatch](../src/roz/runtime/policy/operations.py) 把 `payload` 交给 `json_operation` 生成的函数。它检查操作名，再把参数编码为 JSON 文本，放进内部的 `program` 字段。这里的 `program` 只装一项操作。
2. `Bridge.handle` 解码参数。第 6 次遇到 `pixels`，直接返回测量值，不调用电机。
3. 第 19 次收到 `{"left":0}`。`command` 返回一个待执行的函数，`action()` 才让机器人把左夹爪合上。执行后重新采集观测，替换 `self.obs`。

查看一次动作时，先看 `accepted` 和 `executed`，再核对开度、末端位姿和图像。收到工具回执只说明这次请求有了答复。运动可能被拒绝，也可能只走了一段。

### 里程、关节和评分各走哪条路

在第 516 步，模型能看到“已经抓住”这个判断吗？沿两条路径读就能分清楚。

- **给模型的反馈**　在 [backend.py](../src/roz/benchmarks/behavior/backend.py) 中，`_native_action` 根据已下发的底盘速度和控制周期推算位移。这套里程以出发点为原点，遇到打滑会有偏差。`_link` 结合里程、躯干和手臂关节读数、机器人结构，算出连杆位置。`_camera_observation` 再加上相机安装偏移。模型可以看图、查询可见表面的深度、检查手臂和夹爪状态。
- **留给评分的记录**　在 [episode.py](../scripts/behavior/episode.py) 中，`main` 把目标标识交给 `Witness`。`Recorder.after_step` 每步更新抓取和抬升判定，另外保存目标值、实际下发值和读数。模型没有收到判定。该回合在首次达标后还走了 51 步。

扩展感知工具时，从 [Bridge.handle](../src/roz/benchmarks/behavior/bridge.py) 能拿到的公开观测出发。录制程序能读到某个值，并不意味着这个值可以用于动作决策。

### 出问题先查哪条记录

以 BEHAVIOR 的单回合输出目录为例，按调用号和累计步数串起来看。

| 文件 | 要查的事 |
|---|---|
| `policy-events.jsonl` | 按 `request` 查收到的请求、实际提交的操作和公开回执 |
| `commands.jsonl` | 观察或运动从哪一步开始。只读测量不会写到这里 |
| `steps.jsonl` | 每个控制步的目标、下发值和关节读数是否一致 |
| `rollout.mp4` | 动作前后画面里，物体是否真的跟着夹爪移动 |
| `witness.json` | 独立检查何时满足条件。仅供评分和事后复核 |

例如第 19 次调用从 469 步开始，对照 `steps.jsonl` 的 470–509 步。不要直接按文件行号拼接。查询可以没有控制步，一次请求也可以产生多条记录。

如果要试另一条动作，先用 `roz checkpoints --source "$RUN"` 找到动作前的[检查点](../src/roz/runtime/checkpoint/README.md)。仿真宿主在新目录恢复现场，按原有权限和剩余预算执行替换请求。物理存档和调试结果都不进入正式策略。

## 3. 一条请求怎样执行多步

[策略配置](../configs/policy.json) 默认启用 `hybrid`。模型每次通过同一个 `robot` 入口发出 `command` 和 `payload`。读一次深度可以选 `tool`，已知下一步如何依赖上一步的数值结果时可以选 `execute`。

```mermaid
flowchart TD
  A["Policy.handle 校验 command 和 payload"] --> B{"本轮用哪个适配器"}
  B -->|"三套双臂基准"| C["Interface.dispatch"]
  B -->|"LIBERO-PRO"| D["SegmentInterface.dispatch"]
  C -->|"tool"| E["检查一项操作"]
  C -->|"execute"| F["每次 call 都回到宿主"]
  F --> E
  E --> G["当前基准的 handler"]
  D --> H["SegmentHost"]
  H -->|"只读查询"| I["本地会话"]
  H -->|"动作程序"| J["核对预计步数和剩余预算<br/>交给隔离进程"]
  J --> I
  G --> K["整理公开回执和图像"]
  I --> K
  classDef policy fill:#e4f5ef,stroke:#328577,color:#102c24
  classDef isolate fill:#eaf2ff,stroke:#5980c1,color:#153269
  class A,K policy
  class F,J isolate
```

- **三套双臂基准**　RoboTwin、RoboDojo 和 BEHAVIOR 由 [Policy.handle](../src/roz/runtime/policy/__init__.py) 检查请求，[Interface.dispatch](../src/roz/runtime/policy/operations.py) 将一项操作交给当前基准。支持 `batch` 的只读查询可以合并。
- **短程序**　[program.run](../src/roz/runtime/policy/program.py) 启动隔离进程，用[受限解释器](../src/roz/runtime/restricted.py)执行。三套双臂基准一段最多 6 个操作。程序中的 `call` 只拿到公开 JSON。宿主保留本段最近一次有图的回执中的图片，返回模型前还会做重复图像检查。动作受阻时宿主可以提前结束这段程序。
- **LIBERO-PRO**　共用会话和请求检查。[SegmentInterface](../src/roz/benchmarks/libero/adapter.py) 将请求交给 [SegmentHost](../src/roz/benchmarks/libero/policy.py)。单臂动作段还要申报预计动作数，经[程序段执行器](../src/roz/runtime/segments/README.md)授权。这里不能直接套用双臂的 `call` 格式。

图里两条线由启动时传入的 `INTERFACE` 决定。`Policy` 不判断基准名和臂数。两套控制器即使用相同的臂型，也可以有不同的动作格式和预算。

### 规划时能知道什么

假设模型想比较两条路线。它可以调用 [`preview`](../src/roz/tools/planning/multi/README.md)，一次给出 1 至 4 组目标。每组从当前关节读数开始试算。机器人保持原位，计一次工具调用。

- **RoboDojo**　[Motion.preview](../src/roz/benchmarks/robodojo/joint/motion.py) 用机器人结构和关节限位求解。若返回 `planned=32`、`prefix_steps=20`，表示预计需要 32 步，只检查了即将下发的前 20 步。发动作时会重算。若腕部零件预计重叠，整段不发。转腕中若夹持中心跟不上本步目标，立即暂停并报告偏差。
- **RoboTwin**　[Control.preview](../src/roz/benchmarks/robotwin/control.py) 返回路点数和可用的夹爪角度。闭爪分步下降时，[下降检查](../src/roz/benchmarks/robotwin/checks/README.md) 用运动前后的两帧深度估算间隙。首步越界就原地停下，后续路点越界时尝试缩短这一步。夹爪保持闭合，模型看新画面再决定是否松手。

这两条预检路径都不在模拟器里试走。挡在路上的物体仍要靠画面判断。在 RoboTwin 中，若容器在接触后移动了，模型可在新图中框选圆形或椭圆形开口，用 [`measure_rim`](../src/roz/tools/perception/common/basket.py) 重测中心和方向。外沿尺寸不能说明里面还剩多少空间。

### 取了几次图，模型就会看到几次吗

看 [RoboDojo 031](benchmarks/robodojo.md#逐题结果) 的传送带回合。`hold` 表示机器人保持当前目标，环境继续向前走。每次采集都包括头部和两只腕部的图像。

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

| 入口 | 从模型请求追到动作 |
|---|---|
| [LIBERO-PRO](../scripts/libero/run.py) | [SegmentHost](../src/roz/benchmarks/libero/policy.py) → [本地会话](../src/roz/runtime/session.py) → [仿真后端](../src/roz/benchmarks/libero/backend.py) |
| [RoboTwin](../scripts/robotwin/run.py) | [Episode.handle](../src/roz/benchmarks/robotwin/episode.py) → [Control](../src/roz/benchmarks/robotwin/control.py) → [RobotPort](../src/roz/benchmarks/robotwin/backend.py) |
| [RoboDojo](../scripts/robodojo/run.py) | [Planner._handle](../src/roz/benchmarks/robodojo/joint/planner.py) → [仿真循环](../src/roz/benchmarks/robodojo/joint/deploy.py) → [Motion.execute](../src/roz/benchmarks/robodojo/joint/motion.py) |
| [BEHAVIOR](../scripts/behavior/run.py) | [Bridge.handle](../src/roz/benchmarks/behavior/bridge.py) → [Adapter](../src/roz/benchmarks/behavior/backend.py) 和 [ArmPlanner](../src/roz/benchmarks/behavior/planner.py) |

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
roz config behavior
python -m scripts.benchmarks behavior
PYTHONPATH=src:tests:. python -m unittest benchmarks.test_tool_permissions
```

默认清单会列出 2 个子目标各 25 个实例。本轮成绩只取前 10 个回合。先在配置输出里找 `pixels`，再从 [adapter.py](../src/roz/benchmarks/behavior/adapter.py) 的 `SUPPORTED` 追到 [bridge.py](../src/roz/benchmarks/behavior/bridge.py) 的 `measure`。想练习调试，可以在[独立环境](../tests/native/README.md)给 `pixels` 下断点，再跑 `native.behavior_protocol.Tests.test_pixels`。要检查相机是否依赖仿真坐标，运行[三路相机测试](../tests/benchmarks/test_behavior_fk.py)里的 `test_pixel_queries_follow_depth_and_odometry`。

改完后按[信息边界](development/information-access.md)复核，特别检查内部函数和程序回执。新能力应能说明真实机器人如何取得每个输入，评分与复核证据只能留在宿主侧。
