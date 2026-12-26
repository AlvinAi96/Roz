# 工具、函数、Skill 与自动检查扩展规范

从 [AGENTS.md](../AGENTS.md) 进入。先用下表找到现有实现，读对应 README，再沿一次请求查到实际处理函数和测试。提交前回到本文核对文档清单。这里维护开发规则，模型实际收到的内容由各基准的加载入口决定。

## 先找当前入口

| 想改什么 | 先读哪里 | 沿哪条路径查 |
|---|---|---|
| 模型调用粒度和回放 | [混合策略规范](policy-standard.md) · [运行层](../src/roz/runtime/policy/README.md) | 模式和声明 → 原生操作校验 → 公开回执 → 中断与回放测试 |
| LIBERO-PRO 单臂 | [Agent](../src/roz/agent/README.md) → [运行层](../src/roz/runtime/README.md) → [工具](../src/roz/tools/README.md) | adapter.py 的 model_tool、SDK 与 RobotBroker.handle → 会话命令或受限程序 → catalog.py、robot_api.dispatch 与具体工具 |
| RoboTwin 双臂 | [双臂适配](../src/roz_dual/README.md) | adapter.py 的 INTERFACE → Policy → Episode.handle → objects.py 或 control.py |
| RoboDojo 双臂 | [控制程序](../scripts/robodojo/joint/README.md) | INTERFACE → Policy → planner.py 的 Planner._handle → geometry.py 或 motion.py |
| BEHAVIOR 移动双臂 | [移动抓取](../scripts/behavior/README.md) | INTERFACE → Policy → bridge.py 的 Bridge.handle → measure 或 command |
| 自动检查 | [编写规范](check-standard.md) · [生成清单](../src/roz/checks/README.md) | 公共或基准专属判据 → adapter.py 和 profile.json → 宿主现场执行 → 模型可见字段、证据与测试 |
| 内部计算 | [物体几何](../src/roz_manipulation/README.md) 或调用方所在目录 | 先找实际调用点，核对输入来源、单位和返回值 |
| 策略或经验 | [主 Skill 维护](../.agents/skills/robot-use/README.md) · [技能规范](skill-standard.md) · [版本化经验](../skills/README.md) | 先查加载器和首轮输入，确认谁会读到、在什么条件下启用 |

## 四套入口如何装配

打开[基准索引](../src/roz/benchmarks/README.md)，先看对应的 profile.json，再查 adapter.py、SKILL.md 和上表中的实际调用方。先做[信息接入检查](information-access.md)。从仓库根目录运行 `PYTHONPATH=src python -m roz.benchmarks` 可离线查看四套默认清单。命令末尾可加一个基准名。这个命令不触发模型、仿真或评分。

- 配置声明允许的类别、臂型和操作。适配器声明后端实现范围和机械臂参数。两边匹配后才开放。采用 JSON，四个环境均可用标准库读取。
- 单臂注册还要核对直调权限、批量查询和受限程序。三种双臂协议仍由各自入口执行。模型每个会话只接收一个外层工具。
- 旧 Python 导入委托给同一实现。新代码直接使用分类路径。三个独立服务仍从原路径启动。归档成绩、旧体例文档或历史视频均不能充当新版本成绩。

## 新文件放哪里

1. 模型需要决定何时做、何时停、依据什么反馈调整，写 Skill。模型需要请求宿主提供新能力，定义工具或现有工具内的操作。只有宿主需要的新计算，写内部函数。
2. 给工具选一个主类别。返回观测或测量用 `perception`，只算候选、轨迹或可达性用 `planning`，会发送控制指令用 `action`，核对已有结果用 `verification`。试提即使为了检查也算动作。结束、预算和恢复归运行层。
3. 再选臂型。对臂数无假设的用 `common`，依赖唯一机械臂的用 `single`，需要多个臂的用 `multi`。双臂平台只动一臂时，先判断是否能复用带选臂参数的 common 操作。明确臂数、是否同步、夹爪和传感器要求。
4. 最后确定共享范围。依赖特定协议或回执的操作留在该基准。只有输入、坐标约定、副作用和失败语义一致，且有跨基准测试，才共享实现。共享实现仍需各基准分别开通。

| 位置 | 放什么 |
|---|---|
| `src/roz/tools/<类别>/<臂型>/` | 可复用工具。按能力命名，如 `action/single/wrist_adjust.py` |
| `src/roz/benchmarks/<基准>/` | profile.json 选用能力，adapter.py 转换协议，SKILL.md 写差异。新建私有工具可放入 `ops/<类别>/<臂型>/` |
| `src/roz/functions/<领域>/` | 多个工具共同调用的内部算法。单一调用方的辅助函数就近维护 |
| `.agents/skills/robot-use/SKILL.md` | 跨基准主策略。基准专属语法随各入口迁移，历史经验继续独立管理 |

只在有实现时创建目录。不要按任务名复制工具树，也不要把 common 当成默认位置。增加一级分类前，先说明现有分类无法容纳的具体情形，更新本表与目录索引。

## 怎么写、怎么开放

**工具**　用稳定的操作名。记录外层调用方式、内层名称、适用基准与臂型、权限、输入输出、单位和坐标系、实际动作与预算、失败回执、处理函数及测试。至少给一个合法请求和一个应拒绝的请求。遇到同名不同义的操作，保留各自的参数校验。

**函数**　说明调用者、参数形状和来源、返回值、异常、状态变化。纯计算不读取隐藏环境状态。私有函数按模块约定使用下划线前缀。不要因新增 Python 函数就把它加入模型白名单。受限程序里可直接调用的函数也要按公开接口审查。

**Skill**　按[六项模板](skill-standard.md)写适用条件、操作和停止依据等内容。用公开观测解释如何判断，列出依赖的工具和失败后的下一步。维护者说明留在 README。新增策略先验证加载范围，禁止把已知题解、原生分数或隐藏状态写进默认提示词。

**开放顺序**　先实现并测试，再显式加入目标会话。同步核对声明、示例、内层解析、分发、权限和计费。外层 schema 允许 program 字符串时仍要校验内部字段。未获准的操作即使手写请求也要拒绝。用同一份会话清单约束声明和分发范围，不通过扫描目录自动注册。

## 改完还要更新哪些 Markdown

| 变更 | 同一份变更中要更新 |
|---|---|
| 新增、改名或删除核心目录 | 新目录 README.md、上级 README 的索引、本文入口表。上级无 README 时在最近的模块索引登记。根导航变化时同步 [AGENTS.md](../AGENTS.md) 和[首页](../README.md)，清理旧链接 |
| 新增或修改公开工具 | 所在模块 README 的操作示例、目标基准 README 的可用范围、[工具指南](tool-guides.md) 的对应条目。影响运行权限时更新[运行说明](../src/roz/runtime/README.md) |
| 新增内部函数 | 在函数旁写说明。新增共享模块或改变调用边界时更新所属 README 的调用者与约束。局部辅助函数无需逐个登记 |
| 新增或修改 Skill | 对应 SKILL.md 与本目录 README 的加载条件。模板或加载顺序改变时同步[技能规范](skill-standard.md)。发布经验另更新[版本索引](../skills/README.md) |
| 新基准或新验证流程 | 基准 README、本文入口表、[测试说明](../tests/README.md)。依赖变化补[安装说明](installation.md)，有可复核进展再更新[里程碑](../MILESTONES.md) |

### 新核心目录 README 最小模板

复制以下小节，用相对链接替换占位内容。把新目录链接加到上级索引，并从本目录链回本规范。职责或入口变化时就地修订，避免另存多份规则。

```markdown
# 模块名
- 职责与边界：负责什么，哪些需求去别处。
- 阅读顺序：入口文件 → 分发函数 → 实现 → 测试。
- 扩展步骤：新文件放哪、在哪声明、谁能调用、默认是否启用。
- 接口示例：最小输入、正常回执、失败回执、单位与副作用。
- 验证：依赖、测试命令、预期结果、尚未覆盖的范围。
- 同步维护：上级索引、受影响的指南及扩展规范链接。
```

## 示例与提交前自查

假设只给 LIBERO-PRO 增加腕部微调。先查 tools 中是否已有同义控制。实现后登记 catalog、dispatch、worker、SDK 与 libero_pro/profile.json。放在 `action/single`。记录角度单位、限位拒绝和实际步数。同步工具 README 和工具指南，复查其余三个基准的可见操作和拒绝路径。若只是抽出角度换算函数，保留原接口即可。

- [ ] 从根目录能找到新入口，当前实现和计划中的目录标注清楚。新增、改名和移除涉及的链接已逐个检查。
- [ ] 正常、错误参数、缺能力和不允许的基准都有对应检查。动作未下发时没有伪造成功回执。切换会话后声明和权限无残留。
- [ ] 运行时契约变化执行 `python -m unittest discover -s tests -v`。提示词变化核对实际首轮输入，打包变化验证安装后加载。纯文档改动检查链接和示例与源码是否一致。
- [ ] 交付说明列出改动入口、影响范围、同步的文档、已跑和未跑的验证。在线仿真与原生评分单列，不能用单元测试代替。
