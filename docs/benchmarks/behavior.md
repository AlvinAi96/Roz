# BEHAVIOR

[实验总览](README.md) · [环境与运行](../../scripts/behavior/README.md) · [基准实现](../../src/roz/benchmarks/behavior/README.md)

## 基准介绍

移动双臂机器人要在家庭场景中找到指定物体，靠近、夹住并抬起。

[项目](https://behavior.stanford.edu/) · [源码](https://github.com/StanfordVL/BEHAVIOR-1K) · [2026 规则](https://behavior.stanford.edu/challenge/evaluation.html)

| 项目 | 说明 |
|---|---|
| 硬件平台 | R1 Pro 移动底盘、双臂和物理夹爪 |
| 仿真环境 | OmniGibson 3.9.3，Isaac Sim 6.2.0.0 |
| 可用观测 | 头部与左右腕部画面、像素深度、关节和夹爪反馈 |
| 任务规模 | BEHAVIOR-1K 含 1,000 种活动。[2026 挑战赛](https://behavior.stanford.edu/challenge/evaluation.html)选取 100 种完整活动 |

## 评测方法

**官方评测**　[官方公开自测](https://behavior.stanford.edu/challenge/evaluation.html)每项使用测试实例 0–9，按结束时满足的 BDDL 目标谓词比例计分，再对 100 个活动取平均。

**Roz 评测**　只取“清理垃圾”中的拿起蓝色汽水罐、“打开收音机”中的拿起红色收音机。各测 5 个实例，合计 10 回合。每项相差一次成功，成功率就相差 20 个百分点。

- **初态**　两个子目标交替运行，取 2026 公开训练实例 1–5。实例号是场景配置索引。实例 26 只做自检。
- **上限**　外层请求和内部操作各 80 次，6,000 个控制步，模型会话 1,800 秒。
- **判分**　[独立记录器](../../scripts/behavior/episode.py)在任一控制步同时测到夹住目标、较初始高度升高至少 5 毫米即记成功。没有持续时间要求，末帧不一定仍握持。模型不接收判定，结束后[核验证据](../../scripts/behavior/protocol.py)。

未测试投放垃圾或打开收音机。这里报告抓取子目标成功率，不能换算成官方活动得分，仅供参考。

[任务清单](../../configs/behavior/tasks.json) · [预算与初态](../../configs/behavior/run.json) · [允许的工具](../../configs/behavior/tools.json)

## 任务清单

以下为锁定的评测计划。编号链接到任务配置。中文简写只供查阅，正式回合使用环境提供的原始指令。

| 编号 | 任务类型 | 任务指令简写 | 实例 |
|---|---|---|---|
| [001](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 1 |
| [002](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 1 |
| [003](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 2 |
| [004](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 2 |
| [005](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 3 |
| [006](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 3 |
| [007](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 4 |
| [008](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 4 |
| [009](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 5 |
| [010](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 5 |

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

**导航后抓取**　[ASPIRE 表 4](https://arxiv.org/html/2607.00272v1)的 Task 列。两项各测 25 个种子（1–25）。ASPIRE 的技能库来自种子 26–35。Roz 每项只测 5 个公开训练实例，夹住并抬高 5 毫米即达标，抓取判据和实例未逐一对齐。

| 方法 | 汽水罐 | 收音机 | 两项平均 |
|---|---:|---:|---:|
| CaP-Agent0 | 72% | 56% | 64% |
| ASPIRE | 88% | 88% | 88% |

**完整活动**　[NeurIPS 2025 挑战赛](https://behavior.stanford.edu/challenge/archive/2025/index.html)含 50 个活动。下表取自[官方榜单](https://behavior.stanford.edu/challenge/archive/2025/leaderboard.html)的 Standard 赛道隐藏测试集。Q-score 允许部分得分，范围 0–1。

| 方法 | 整项成功率 | Q-score |
|---|---:|---:|
| [Robot Learning Collective · π₀.₅](https://github.com/IliaLarchenko/behavior-1k-solution) | 12.40% | 0.2599 |
| [Comet](https://github.com/mli0603/openpi-comet) | 11.40% | 0.2514 |

[后续 π₀.₅ 研究](https://arxiv.org/abs/2610.37917)在 2025 公开测试集报告 Q-score 0.39。以上均为完整任务。Roz 只复测两个抓取子目标，没有测完整活动或 Q-score。另见 [BEHAVIOR-1K 原论文](https://proceedings.mlr.press/v205/li23a)和 [2026 规则](https://behavior.stanford.edu/challenge/evaluation.html)。

## 复现

按[安装说明](../../scripts/behavior/reproduce/README.md)准备数据和新系列。先核验首题，再按原顺序累计运行至第 10 回合。标准清单含 50 回合。跑完这 10 回合后，`report` 中两项的 `completed` 均应为 5。各自用 `wins / 5` 计算成功率。完整清单未跑满时 `roz_pct` 为空。

```bash
export ROZ_POLICY_MODE=hybrid
RUN=scripts/behavior/reproduce/run.sh
bash "$RUN" check
bash "$RUN" smoke
bash "$RUN" formal --max-cases 1
bash "$RUN" formal --max-cases 10
bash "$RUN" report
```
