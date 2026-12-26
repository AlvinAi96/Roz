# Roz 开发约定

只做仿真。默认关闭 `privileged`、`task_prior` 和 `trusted_code`。ASPIRE 保持独立，引用时注明来源。

## 修改前

1. 看[扩展规范](docs/extension-guide.md)和目标目录的 README，确认基准、臂型、输入、输出和失败处理。
2. 从实际调用点读到实现。单臂从 [CLI](src/roz/cli.py) 进入，其余入口见[评测脚本](scripts/README.md)。
3. 改在线行为先过[信息接入检查](docs/information-access.md)。改请求或执行再看[混合策略](docs/policy-standard.md)。执行机器人任务先读[通用 Skill](.agents/skills/robot-use/SKILL.md)。

## 代码放哪里

| 修改内容 | 入口 | 原则 |
|---|---|---|
| 模型可选工具 | [tools](src/roz/tools/README.md) | 先分感知、规划、操作、验证，再分 common、single、multi |
| 内部计算 | [functions](src/roz/functions/README.md) | 不注册给模型，不绕过工具读环境 |
| 基准权限 | [benchmarks](src/roz/benchmarks/README.md) | 在目标 profile.json 声明，适配器校验，其他基准默认拒绝 |
| 模型指引 | [Skill](docs/skill-standard.md) | 共性放主 Skill，差异放对应基准的 SKILL.md |
| 自动检查 | [checks](docs/check-standard.md) | 公共判据放 checks/common，专属判据放基准 checks |
| 执行与证据 | [runtime](src/roz/runtime/README.md) · [records](src/roz/records/README.md) | 动作经预算入口，记录实际执行量 |

一个文件解决一类问题。优先复用已有实现。接口标识符使用英文，关键约束、状态变化和失败回退用中文说明。移除已替代的入口和无调用者的重复代码。

## 信息边界

- 策略、工具、程序和在线页面只能使用任务原句、允许的传感器、机器人标定和本轮反馈。禁止仿真真值、隐藏任务标签、旧解法和按题目预填参数。
- 模型自行决定结束。原生评分与策略隔离，禁止奖励、抓取判定、完成标记或检查点回流。程序、子任务和终局分别记录。
- Checkpoint 仅供宿主调试。恢复不返还动作、程序或时间。若环境无法恢复，注明回放能验证什么。

## 测试和评测

1. 运行 `python -m unittest discover -s tests -v`。改检查后运行 `PYTHONPATH=src python -m roz.checks --write`。核对模型声明、越权拒绝、实际动作数和文档链接。跳过、未测和 UNKNOWN 分列。
2. 排错优先用检查点或离线回放，验证后从干净初态重跑。保留失败和中断，记录原因与开销。禁止挑分重试。
3. 正式评测固定模型、预算、权限、任务、种子和干净提交。运行源码、配置或 Skill 变化后重新验收。开发、正式、对照各用独立目录，录像和运行数据放在仓库外。
4. 获准后从每套一题开始。默认串行，获准并发时遵守本次上限及独占锁。隔离设备、会话、端口和目录。检查额度、内存、显存和磁盘，遇到限流、断流或异常暂停补位。
5. 逐题核验观测、决策、回执、原生判定、录像和完整耗时。记录模型往返、工具、程序、控制步、图片、输入输出 Token 与估价。缺回执记未知，估价与账单分开。
6. 比较前核对版本、控制器、初态和并发条件。口径不同只作参考。说明已验证范围和未覆盖项，不能用计划或其他基准的成绩代替实测。

## 文档和提交

- 新增核心目录就写 README 并更新上级索引。能力增删或改名时同步所属 README、声明、指南和测试，逐项核对[更新清单](docs/extension-guide.md)。实验只进[实验目录](docs/benchmarks/README.md)。
- 每页只回答一类问题。先写用途或结论，映射用表格，操作给可执行命令。删掉重复背景、过期成绩和本机路径。
- 主动完成实现、验证与复核。遇到必须由负责人决定的授权、目标冲突或口径变化时，说明事实、影响和待决项，先继续独立工作。
- Codex 新提交的作者和提交者均为 `codex <codex@openai.com>`。提交前检查 `git var GIT_AUTHOR_IDENT` 和 `git var GIT_COMMITTER_IDENT`，提交后检查 `git log -1 --format='%an <%ae> / %cn <%ce>'`。保留他人署名，不改历史或全局配置。[贡献记录](CONTRIBUTORS.md)只列实际贡献。
