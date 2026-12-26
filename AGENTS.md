# Roz 开发约定

## 开发质量与评测节奏

修改模型请求、程序执行或回放时，先读[混合策略与验证](docs/policy-standard.md)。

- 同时看原生效果、完整耗时和 Token 成本。在相同模型、任务、初态、观测权限和预算下比较，明确基线版本、不可比项与失败样本。分别记录模型往返、工具调用、程序段、控制步、图片、输入输出 Token 与费用。缺少用量回执时标未知，估价与账单分开。
- 设计优先可读、通用、易扩展。复用已有实现，公共规则集中维护，基准差异留在适配器。不要堆叠空抽象、复制执行器或硬编码单题解法。任何优化都不得靠仿真特权信息、任务先验、隐藏评分或绕开预算获得。
- 接到开发任务后主动完成实现、验证、修复、文档和复核。能查证的技术细节自行解决。必须由用户决定的目标冲突、授权或评测口径问题，停止相关步骤，说明已验证事实和待决选项。不要用未运行的计划替代交付。
- 获准评测后先做单元测试与离线检查，再小批运行。默认串行，用户允许并发时按指定上限调度，上限按当前任务授权确定，不沿用上轮数字。当前评测从四题开始，模型连接和资源稳定时最多八题。先检查显存和模型额度，隔离设备、端口、目录和会话，遵守各基准的独占锁。对比时间时标明并发条件，异常时暂停补位。跨四套基准从每套一题开始，逐题检查回执、原生结果、完整耗时、录像和成本。遇到限流、断流或异常先保全现场、定位原因，避免盲目重试和扩大批量。
- 在协议允许的开发运行中保存阶段检查点、调用和观测证据。先从检查点或离线回放验证修复，确认后再从干净初态完整验证。没有安全快照能力时明确记录可复现边界。原始状态仅供宿主调试，禁止提供给策略。开发回放不计正式成绩，保留所有失败及开销。
- 最终评测前固定任务、种子和预算，用同一提交的干净检出运行，逐题记录提交、实际配置与原生判定。改变上线代码、配置或 Skill 后重跑验收清单。交付报告和运行产物放在被测工作树之外。开发样本、正式样本和基线分开，控制器或评分条件有变化时单列，不据此声称策略提升。

## Codex 提交身份

- 由 Codex 创建的新提交，作者和提交者名称都使用全小写 `codex`。本仓库沿用 `codex@openai.com`，不要使用 `codex@localhost`。保留其他贡献者的原始署名。
- 提交前用 `git var GIT_AUTHOR_IDENT` 和 `git var GIT_COMMITTER_IDENT` 核对。新工作树未配置时使用 `git -c user.name=codex -c user.email=codex@openai.com commit`，避免改变其他工作树或全局身份。提交后用 `git log -1 --format='%an <%ae> / %cn <%ce>'` 复核。
- [项目贡献者](CONTRIBUTORS.md)记录实际贡献。GitHub 的[贡献者图表](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-a-projects-contributors)另依赖账号关联邮箱和默认分支。不得为调整署名自行重写历史或授予仓库权限。

## 扩展工具、函数、Skill 或 benchmark 前必读

修改在线策略、观测、规划、控制或评分前，逐项执行[信息接入检查](docs/information-access.md)，交付时说明验证范围和未覆盖路径。

先读[扩展规范](docs/extension-guide.md)和目标目录 README，沿当前入口核对模型声明、权限和实现。先说明本次属于哪一层、哪个基准、哪类工具和哪种臂型。计划中的目录不能当作已接入的接口。

新增核心目录时按规范创建 README.md，更新上级索引和规范入口表。新增、改名、删除能力时按规范的文档清单同步修改，在交付时列明更新的文档、隔离验证和未测项。

先看 [MILESTONES.md](MILESTONES.md) 确认里程碑、缺口和验证顺序。用户的[需求说明书](https://my.feishu.cn/docx/VMw1dbOuwo9nMxxcIKwcRse6nep)和[独立开发方案](https://my.feishu.cn/docx/Wm4XdCjSsoZ8Brxe5OFcamNynjf)分别描述目标与实现约定。旧版实验只证明当时的结果。

## 自动检查与异常处置

- 先查[检查清单](src/roz/checks/README.md)和[编写规范](docs/check-standard.md)。公共判据放在 `src/roz/checks/common/`，专属判据放在对应基准的 `checks/`。模型可选诊断继续沿用工具层。
- 新增或修改检查时，同步适配器的输入源、profile.json、实际调用点、目录说明和测试。执行 `PYTHONPATH=src python -m roz.checks --write`。检查模型实际可见字段和动作下发次数，回合处置不能代替终局判分。

## 修改前后

1. 说明修改入口、输入输出、错误处理、验收用例和可见结果。涉及需求、跨模块接口或评测口径变化，说明影响并由负责人决定取舍。
2. 从 [CLI](src/roz/cli.py) 沿真实调用进入模块。一个文件聚焦一项职责。函数说明、关键调用、失败回退和状态变化用中文，接口标识符沿用英文。
3. 同步更新模块 README，写明职责、设计、核心文件、阅读入口、接口示例、依赖与验证。运行时契约变化必须执行 `python -m unittest discover -s tests -v`。原生用例需按[安装文档](docs/installation.md)配置依赖。
4. 保留失败记录，更新里程碑与证据。环境、模型、控制器、观测权限和代码版本要能复查。未验证、跳过和 UNKNOWN 均不能记为通过。
5. 机器人任务先读 [操作 Skill](.agents/skills/robot-use/SKILL.md)。本项目只支持仿真，不添加隐式真机动作。保持 ASPIRE 独立，记录参考来源。

## 模块依赖

CLI 组装任务。Agent 只通过任务接口访问会话。运行层统一控制预算、分支、执行和记录。工具经环境接口读传感器，所有动作经预算入口。评测复用运行层，网页只读记录。

## 信息与验收边界

- 默认 `privileged=false`、`task_prior=false`、`trusted_code=false`。显式特权对照与默认模式分测。预训练知识仍存在。
- 运行中禁止向默认 Agent、程序或网页提供奖励、完成标志、原生抓取或目标判定、资产几何、隐藏状态、原始检查点或旧任务解法。封存后独立评分，宿主结束后才展示。
- 分开记录程序、子任务和任务判定。恢复不退还动作、程序或时间。保留所有声明的失败与中断，不擅自重试。
- 新基准必须有该基准的实际在线观测、分段程序、宿主反馈、后续决策与原生终局证据。脚本、接口示例或其他基准的成绩不能替代。
- [验收产物](artifacts/README.md)可独立复核。运行目录、认证数据、私有文档和本机维护脚本不进入产品仓库。

## 目录索引

[基准注册](src/roz/benchmarks/README.md) · [内部函数](src/roz/functions/README.md) · [技能规范](docs/skill-standard.md)

- [编程策略](src/roz/agent/README.md) → [运行与分支](src/roz/runtime/README.md) → [工具](src/roz/tools/README.md) → [环境](src/roz/envs/README.md)
- [任务记忆](src/roz/memory/README.md) · [运行记录](src/roz/records/README.md) · [评测](src/roz/eval/README.md) · [回放](src/roz/web/README.md)
