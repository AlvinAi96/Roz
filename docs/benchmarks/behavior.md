# BEHAVIOR

[实验总览](README.md) · [逐题录像](#逐题结果) · [同类项目](#同类项目) · [复现](#复现)

**抓取子目标通过 10/10（100.0%）**　·　**复核后 10/10（100.0%）**

平均每回合 395.7 秒、354,046 Token，估价 0.357 美元。

模型为 `gpt-6.3-astra`，推理强度为 `medium`，混合使用工具调用和短程序。

## 基准介绍

移动双臂机器人要在家庭场景中找到指定物体，靠近、夹住并抬起。

**基准官方介绍：**[项目](https://behavior.stanford.edu/) · [源码](https://github.com/StanfordVL/BEHAVIOR-1K) · [2026 规则](https://behavior.stanford.edu/challenge/evaluation.html)

| 项&#8288;目 | 说&#8288;明 |
| --- | --- |
| 硬件平台 | R1 Pro 移动底盘、双臂和物理夹爪 |
| 仿真环境 | OmniGibson 3.9.3，Isaac Sim 6.2.0.0 |
| 可用观测 | 头部与左右腕部画面、像素深度、关节和夹爪反馈 |
| 任务规模 | BEHAVIOR-1K 含 1,000 种活动，2026 挑战赛选取其中 100 种 |

## 评测方法

**官方评测**　[2026 公开自测](https://behavior.stanford.edu/challenge/evaluation.html)每项活动使用测试实例 0–9。结束时计算已满足的目标条件（BDDL 谓词）占比，再对 100 项活动取平均。

**Roz 评测**　从“清理垃圾”和“打开收音机”中各取一项抓取任务。机器人只需拿起蓝色汽水罐或红色收音机，后续投放垃圾和打开收音机不计分。

- **初态**　每项使用 2026 公开训练实例 1–5，每个实例跑一次。同一编号先测汽水罐，再测收音机。实例 26 仅供自检。
- **上限**　外层请求和内部操作各 80 次，6,000 个控制步，模型会话 1,800 秒。
- **判分**　只要在同一个控制步中，夹爪夹住目标且目标比初始位置高至少 5 毫米，[独立记录器](../../scripts/behavior/episode.py)就记为通过。模型看不到评分结果。
- **运行**　2026 年 12 月 29 日 07:26–10:05（上海时间），逐个运行 10 回合，均在首轮完成。

这两项抓取的成功率不能换算成官方活动得分。

[环境与运行](../../scripts/behavior/README.md) · [基准实现](../../src/roz/benchmarks/behavior/README.md) · [任务清单](../../configs/behavior/tasks.json) · [预算与初态](../../configs/behavior/run.json) · [允许的工具](../../configs/behavior/tools.json)

## 结果汇总

| 任&#8288;务&#8288;类&#8288;型 | 任&#8288;务&#8288;指&#8288;令 | 首&#8288;题&#8288;视&#8288;频 | 抓&#8288;取&#8288;判&#8288;定 | 复&#8288;核&#8288;后 |
| --- | --- | --- | --- | --- |
| 抓取汽水罐 | 拿起蓝色汽水罐 | `001` | 5/5（100.0%） | 5/5（100.0%） |
| 抓取收音机 | 拿起红色收音机 | `002` | 5/5（100.0%） | 5/5（100.0%） |

## 逐题结果

点击「视频观看」列的 **MP4** 即可播放，无需登录飞书。左侧是头部视角，右上和右下分别是左腕和右腕视角。

**1 倍速只回放仿真动作，不含模型推理等待。** 第 `001` 题录像长 18.6 秒，实际耗时 394.5 秒。

**成功¹** 表示沿用本地抓取判定，共 10 回合。判分不要求一直握到最后。

| 抓&#8288;取&#8288;对&#8288;象 | 实&#8288;例 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | --- |
| 汽水罐 | 1 | 拿起蓝色汽水罐 | `001` | 通过 | [MP4](https://my.feishu.cn/file/J7pmb1aUuoSeroxV0sgcfDOJnEh) | 成功¹ |
| 收音机 | 1 | 拿起红色收音机 | `002` | 通过 | [MP4](https://my.feishu.cn/file/SFBQbsONfo7TDgxkRllciCZPnhh) | 成功¹ |
| 汽水罐 | 2 | 拿起蓝色汽水罐 | `003` | 通过 | [MP4](https://my.feishu.cn/file/C1dHbxlP2ofLFlxQFf0cSFjwnTd) | 成功¹ |
| 收音机 | 2 | 拿起红色收音机 | `004` | 通过 | [MP4](https://my.feishu.cn/file/GoQSbzAvco3tBsxxXSDchCYznye) | 成功¹ |
| 汽水罐 | 3 | 拿起蓝色汽水罐 | `005` | 通过 | [MP4](https://my.feishu.cn/file/Y8Gwb58U0oHeg1x722DcVQALn4b) | 成功¹ |
| 收音机 | 3 | 拿起红色收音机 | `006` | 通过 | [MP4](https://my.feishu.cn/file/Hz6EbmZmpoNuVjxImkEcUYsDn4b) | 成功¹ |
| 汽水罐 | 4 | 拿起蓝色汽水罐 | `007` | 通过 | [MP4](https://my.feishu.cn/file/FpkYb4uB6ofXKgxc7w6cm3HanDh) | 成功¹ |
| 收音机 | 4 | 拿起红色收音机 | `008` | 通过 | [MP4](https://my.feishu.cn/file/JQcEbU3JroFPnjxLwPPcmF7Lnne) | 成功¹ |
| 汽水罐 | 5 | 拿起蓝色汽水罐 | `009` | 通过 | [MP4](https://my.feishu.cn/file/AQwRbCOGjobjCdx5cPwcpxNFnsh) | 成功¹ |
| 收音机 | 5 | 拿起红色收音机 | `010` | 通过 | [MP4](https://my.feishu.cn/file/AwGibMHteoRonAxPTzBci7axnzh) | 成功¹ |

<details>
<summary>任务名和指令原文</summary>

| 抓&#8288;取&#8288;对&#8288;象 | 任&#8288;务&#8288;名 | 英&#8288;文&#8288;指&#8288;令&#8288;原&#8288;文 |
| --- | --- | --- |
| 汽水罐 | `picking_up_trash` | pick up the blue can of soda |
| 收音机 | `turning_on_radio` | pick up the red radio |

</details>

<details>
<summary>逐题片长、总耗时、Token 和估价</summary>

- **片长**　[记录器](../../scripts/behavior/episode.py)保留首尾画面，中间每 6 个控制步取一帧，以每秒 5 帧播放。平均每段 16.8 秒。
- **总耗时**　从启动到退出，含环境加载、模型推理、感知、规划和动作执行。平均每回合 395.7 秒。用总耗时减去片长无法算出推理时间。

推理请求按服务回执计数。Token 包含输入和输出，费用按[项目费率](README.md#费用怎么算)估算。

| 编&#8288;号 | 片&#8288;长&#8288;（秒） | 总&#8288;耗&#8288;时&#8288;（秒） | Token | 推&#8288;理&#8288;请&#8288;求 | 图&#8288;像 | 估&#8288;价&nbsp;$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `001` | 18.6 | 394.5 | 354,326 | 23 | 36 | 0.349 |
| `002` | 21.6 | 415.0 | 539,926 | 30 | 45 | 0.498 |
| `003` | 11.2 | 346.2 | 200,794 | 16 | 27 | 0.249 |
| `004` | 19.2 | 393.2 | 388,988 | 25 | 39 | 0.390 |
| `005` | 18.6 | 438.1 | 403,411 | 26 | 36 | 0.373 |
| `006` | 11.2 | 357.6 | 377,680 | 25 | 30 | 0.368 |
| `007` | 27.8 | 494.7 | 456,859 | 29 | 39 | 0.423 |
| `008` | 12.4 | 379.6 | 344,757 | 23 | 30 | 0.367 |
| `009` | 17.2 | 414.2 | 302,531 | 21 | 33 | 0.318 |
| `010` | 10.4 | 324.1 | 171,183 | 15 | 21 | 0.232 |

</details>

## 失败分析

本次没有判定失败的回合。

## 同类项目

### RUA · 导航后抓取

Roz 每项测 5 个实例，ASPIRE 每项测 25 个种子。场景和抓取判据未逐一核对，成功率仅供参考。

| 方&#8288;法 | 基&#8288;模 | 最&#8288;早&#8288;发&#8288;布&#8288;时&#8288;间 | 汽&#8288;水&#8288;罐 | 收&#8288;音&#8288;机 | 两&#8288;项&#8288;平&#8288;均 | 平&#8288;均&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;耗&#8288;时 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Roz](#逐题结果) | GPT-6.3&nbsp;Astra<br>`medium` | 2026-12-31<br>（计划） | 100% | 100% | 100% | 352,784 | 395.7&nbsp;秒 |
| [ASPIRE](https://arxiv.org/html/2607.00272v2#S3.T3) | Claude&nbsp;Opus&nbsp;4.6 | [2026-06-30](https://arxiv.org/abs/2607.00272v1) | 88% | 88% | 88% | 未报告 | 未报告 |
| [ASPIRE](https://arxiv.org/html/2607.00272v2#S3.T3) | Claude&nbsp;Opus&nbsp;5 | [2026-06-30](https://arxiv.org/abs/2607.00272v1) | 100% | 92% | 96% | 未报告 | 未报告 |
| [ASPIRE](https://arxiv.org/html/2607.00272v2#S3.T3) | Claude&nbsp;Opus&nbsp;5.5 | [2026-06-30](https://arxiv.org/abs/2607.00272v1) | 100% | 100% | 100% | 未报告 | 未报告 |
| [ASPIRE](https://arxiv.org/html/2607.00272v2#S3.T3) | GPT-6&nbsp;Astra | [2026-06-30](https://arxiv.org/abs/2607.00272v1) | 96% | 96% | 96% | 未报告 | 未报告 |

- **Roz** 根据当前画面调用工具或编写短程序。平均输入含缓存读取，加上输出后每回合为 354,046 Token。
- [ASPIRE](https://github.com/NVlabs/ASPIRE) 根据执行反馈分段生成程序。作者用种子 26–35 积累技能，用[种子 1–25 评测](https://arxiv.org/html/2607.00272v2#A2.T7)。上表取[论文表 3](https://arxiv.org/html/2607.00272v2#S3.T3)的抓取任务成功率（Task），不计单独的导航成功率（Nav）。

ASPIRE 的首发日期按论文初版填写，四组成绩来自 [2026 年 10 月修订版](https://arxiv.org/abs/2607.00272v2)。论文未报告这两项抓取的平均输入 Token 和耗时。

## 复现

从[评测所用的代码版本](https://github.com/AlvinAi96/Roz/tree/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)运行，保持 `gpt-6.3-astra`、`medium`、`hybrid` 和默认信息权限。

按[安装说明](../../scripts/behavior/reproduce/README.md#安装和自检)准备环境和数据。在仓库根目录运行，沿用数据目录 `P` 和显卡编号 `GPU_ID`，为本次复现选一个未使用的 `SERIES`。

**`--max-cases 10` 是两项合计的上限。** 省略该参数会运行默认清单的全部 50 回合。

```bash
# 保存复现脚本路径，后续命令都从这个入口运行。
RUN=scripts/behavior/reproduce/run.sh

# 启用工具与短程序混合模式，为自检和正式评测指定同一个新批次。
export ROZ_POLICY_MODE=hybrid SERIES=pickup01

# 查看默认清单和预算，无需 GPU，也不会调用模型。
bash "$RUN" plan

# 检查评测协议、GPU 依赖和 Codex CLI。
bash "$RUN" check

# 用实例 26 自检两项任务，不调用在线模型，不计分。
bash "$RUN" smoke

# 调用在线模型，先跑第 1 回合，拿起蓝色汽水罐。
bash "$RUN" formal --max-cases 1

# 确认首回合记录完整后，沿用同一批次续跑剩余 9 回合。
bash "$RUN" formal --max-cases 10

# 核验已有回合，把两项任务的通过数写入 comparison.json。
bash "$RUN" report
```

在 `$P/runs/$SERIES/formal/comparison.json` 中[核对回合数](../../scripts/behavior/reproduce/README.md#核对回合数)。两项的 `completed` 都应为 5，两个 `wins` 相加再除以 10 即为本次成功率。只跑 10 回合时，完整清单的 `roz_pct` 为 `null`。
