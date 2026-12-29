# Roz 开发约定

## 开始修改

1. 从[源码导航](src/roz/README.md)找到调用入口，阅读所在目录的 README。新增能力对照[扩展清单](docs/development/extension-guide.md)。
2. 调整模型、预算或已有工具，先查[配置](configs/README.md)和 `roz config <基准名>`。新增操作才改适配器和实现。
3. 调整模型交互时核对[混合策略](docs/development/policy-standard.md)和[技能规范](docs/development/skill-standard.md)。执行任务前读[主 Skill](src/roz/skills/common/SKILL.md)及本基准补充。

## 信息边界

**开发完成后、启动评测前，必须按[可接入信息检查](docs/development/information-access.md)逐项复核。**

- 仅使用任务原句、本轮获准的传感器、标定和执行回执。不得把仿真特权信息或任务先验用于模型决策、规划、执行或在线纠错。默认关闭 `privileged`、`task_prior`、`trusted_code`。
- 检查提示、工具、内部函数、生成程序、网页和错误回执。固定公开输入，替换隐藏字段或让读取报错，复核声明、动作、预算和停止时机。
- 模型依据可见反馈结束，宿主独立评分。终局、奖励、抓取真值、旧轨迹和检查点不得回流。恢复现场不返还时间或动作预算。
- 运行下列边界测试，并在交付时说明检查过的路径与未覆盖项。

```bash
PYTHONPATH=src:tests:. python -m unittest -v agent.test_access agent.test_sensor_boundary benchmarks.test_evaluation_boundary benchmarks.test_tool_permissions
```

## 凭据与脱敏

- 内部资料对照代码、配置和测试整理为仓库说明，不放飞书内部链接。
- 仅 [LIBERO-PRO 的 40 段录像](docs/benchmarks/libero.md#逐题结果)和 [BEHAVIOR 的 10 段录像](docs/benchmarks/behavior.md#逐题结果)获准凭链接观看。父目录、录像索引和复现包保持私有。换批前重新确认授权，逐题核对文件摘要、所有者和访问权限，验证未登录播放后更新[清单校验](tests/benchmarks/test_project_layout.py)。链接不得含签名、凭据或下载参数。
- 密钥、账号文件、私钥和原始运行目录留在仓库外。示例只用虚构值。新增敏感文件类型时同时检查 [Git 忽略规则](.gitignore)、[源码包](MANIFEST.in)和[安装包](pyproject.toml)。忽略规则对已跟踪的文件无效。
- 写入模型回执、事件和诊断前，统一用 [redact](src/roz/records/redaction.py) 处理记录副本。先脱敏再计算记录摘要，保留调用编号、用量和费用。不得改动发给模型和控制器的请求或用于恢复的仿真状态。
- 用[虚构凭据测试](tests/runtime/test_redaction.py)检查请求、响应和错误。提交前核对 `git diff --cached`，可用 `gitleaks git --pre-commit --staged --redact=100` 扫描暂存内容。分享前另查程序源码、原始输出、截图和录像。发现真实凭据时不要贴出原值，立即通知负责人撤销或轮换。

## 代码与文档

- 四套基准共用 [Policy.run 和 Policy.handle](src/roz/runtime/policy/README.md)。默认保留单次调用与受限程序混用。公共层只处理共用协议，不按任务或基准名分流。
- 新接基准时接入[检查点](src/roz/runtime/checkpoint/README.md)。物理数据只留在仿真宿主。用独立进程验证原动作、替换动作和剩余预算。无法直接恢复时明确标注，不可静默改用旧回执。
- [本体](src/roz/robots/README.md)定义关节和坐标约定。基准专属参数校验、控制协议放在各自的 `spec.py`、`adapter.py`，任务清单校验放在 `scripts/<基准>/catalog.py`。新增基准先读[扩展清单](docs/development/extension-guide.md)。
- 只保留有调用方的实现。按[工具](src/roz/tools/README.md)、[函数](src/roz/functions/README.md)、[技能](src/roz/skills/README.md)和[适配器](src/roz/benchmarks/README.md)各自的职责扩展。复用相同逻辑，避免为单题增加分支。ASPIRE 保持独立，引用时注明来源。
- 新建核心目录要有 README 和上级链接。新增、迁移或删除能力，同步配置、所属说明、示例、测试和打包清单。工具表按基准列出用途、输入和输出，链接实际源码。每个测试文件都要列在所在目录的 README。
- README 先写职责和适用范围，再用两列短表逐个说明脚本，最后给出一次实际调用或验证命令。区分共用逻辑和特定基准，避免把调用方当成臂型限制。长参数和错误码用独立代码块或折叠详情。实验结果只在[实验目录](docs/benchmarks/README.md)维护，首页引用摘要。
- 提交前跑[测试](tests/README.md)，核对链接及安装包。变更检查项后执行 `python -m roz.checks --write`。调整 RoboDojo 执行代码后先审查差异，再按[协议](scripts/robodojo/README.md)更新摘要。

## 评测与交付

1. 固定干净提交、模型、推理强度、预算、设备、权限、任务和初态。开发会话的 Fast 设置只用于开发，评测使用独立配置。开发、正式和历史结果分目录保存。代码、配置或 Skill 有变动须用交付版本重新验收。
2. 获准后每套先跑一题。比较最早全量记录的成功率、完整耗时和 Token，明显退化先定位。权限、控制器、任务或统计口径有差异时单列。
3. 并发按本次授权与实际余量控制。基准独立补位，隔离显卡、会话、目录和端口。检查额度、显存、内存和磁盘。限流或断流时暂停受影响的队列。大文件放数据盘，校验后清理临时副本。
4. 先用检查点或封存回放排错。保留所有中断、失败和开销。只对无有效终局的中断从同一初态补测，严禁挑分。首轮、有效终局与人工复核分别报告。
5. 核对观测、决策、动作回执、录像和判定。记录模型请求、工具、程序、图片、控制步、耗时、输入输出 Token 和估价。缺失记未知，费用与实付区分。
6. 只跑部分清单时，按正式记录核对任务、实例和回合数，同步首页、实验总览、分报告和复现命令。区分默认清单、实际计分和自检范围。
7. 已获授权的更新直接推到指定分支并回读校验。私有录像、原始运行记录、账号和未获准的云盘链接留在仓库外。只有目标冲突、权限不足或评测口径需改变时才请负责人决定。

## 提交身份

新提交的作者和提交者都用 `codex <codex@openai.com>`。保留他人署名，不改历史或全局配置。

```bash
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
git log -1 --format='%an <%ae> / %cn <%ce>'
```
