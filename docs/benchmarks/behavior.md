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

**Roz 评测**　只取“清理垃圾”中的拿起蓝色汽水罐、“打开收音机”中的拿起红色收音机。各测 25 个实例，合计 50 回合。

- **初态**　两个子目标交替运行，均用 2026 公开训练实例 1–25。实例号是场景配置索引。实例 26 只做自检。
- **上限**　外层请求和内部操作各 80 次，6,000 个控制步，模型会话 1,800 秒。
- **判分**　[独立记录器](../../scripts/behavior/episode.py)要求同一控制步夹住目标且相对初始高度升高至少 5 毫米。[回合核验](../../scripts/behavior/protocol.py)检查证据。真值不反馈给模型。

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
| [011](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 6 |
| [012](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 6 |
| [013](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 7 |
| [014](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 7 |
| [015](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 8 |
| [016](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 8 |
| [017](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 9 |
| [018](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 9 |
| [019](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 10 |
| [020](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 10 |
| [021](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 11 |
| [022](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 11 |
| [023](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 12 |
| [024](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 12 |
| [025](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 13 |
| [026](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 13 |
| [027](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 14 |
| [028](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 14 |
| [029](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 15 |
| [030](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 15 |
| [031](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 16 |
| [032](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 16 |
| [033](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 17 |
| [034](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 17 |
| [035](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 18 |
| [036](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 18 |
| [037](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 19 |
| [038](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 19 |
| [039](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 20 |
| [040](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 20 |
| [041](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 21 |
| [042](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 21 |
| [043](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 22 |
| [044](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 22 |
| [045](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 23 |
| [046](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 23 |
| [047](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 24 |
| [048](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 24 |
| [049](../../configs/behavior/tasks.json#L2) | 抓取汽水罐 | 拿起蓝色汽水罐 | 25 |
| [050](../../configs/behavior/tasks.json#L3) | 抓取收音机 | 拿起红色收音机 | 25 |

## 同类项目

以下为作者报告值，协议不同，仅供参考。

| 方法 | 汽水罐 | 收音机 | 两项平均 | 评测口径 |
|---|---:|---:|---:|---|
| [CaP-Agent0](https://arxiv.org/html/2607.00272v1) | 72% | 56% | 64% | 表 4 的 Task 列，每项 25 个种子 |
| [ASPIRE](https://arxiv.org/html/2607.00272v1) | 88% | 88% | 88% | 同表，使用开发实例积累的技能库 |

表中为导航后抓取的任务成功率。两项平均由表中数据计算。版本、技能库与抓取判据未逐项对齐。

## 复现

按[安装说明](../../scripts/behavior/reproduce/README.md)准备数据和新系列。核验首题后逐步把 `--max-cases` 增到 50。参数为累计回合数。

```bash
export ROZ_POLICY_MODE=hybrid
RUN=scripts/behavior/reproduce/run.sh
bash "$RUN" check
bash "$RUN" smoke
bash "$RUN" formal --max-cases 1
bash "$RUN" report
```
