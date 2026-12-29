# 四套仿真评测

## 模块职责

按基准查评测版本、范围和成本。点击表中基准名，可看任务指令、初态、判分、失败分析、同类项目和复现步骤。

**LIBERO-PRO** 在 [7e4402d](https://github.com/AlvinAi96/Roz/commit/7e4402d70b84d738eb539f215380a8523ad34395) 单独复测。**其余三套** 使用 [c198b64](https://github.com/AlvinAi96/Roz/commit/c198b6467029bb5d774f4a20c0d05ce03d42e5d9) 的 94 个回合，未重跑。模型均为 `gpt-6.3-astra`，推理强度 `medium`，单次调用和短程序可混用。

| 基准 | 范围 | 通过 | 首轮 | 平均秒 | 平均 Token |
| --- | --- | --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 四组各 10 题，各一初态 | 36/40（90.0%） | 36/40 | 272.5 | 674,758 |
| [RoboTwin](robotwin.md) | 50 题，各一 Clean 初态 | 36/50（72.0%） | 36/50 | 154.2 | 276,040 |
| [RoboDojo](robodojo.md) | Agent Track 34 题，布局 0 | 28/34（82.4%） | 28/34 | 571.8 | 2,353,486 |
| [BEHAVIOR](behavior.md) | 2 项抓取，各 5 回合 | 10/10（100.0%） | 10/10 | 395.7 | 354,046 |

按每题首个有效终局计分。首轮通过数不含中断后的补测。保留所有有效失败，人工复核只作附注。录像与复现包私有保存，按基准名和三位编号定位。

四套任务和判据不同，成绩均为本地工程结果。开发时查看过部分同题的试跑。RoboDojo 未覆盖隐藏布局，BEHAVIOR 只测抓取子目标。各套与官方的差异见分报告。

[此前四套联测的 134 个回合](https://github.com/AlvinAi96/Roz/blob/5f3f0123cb08907b2b3d003041862df6292ce4f3/docs/benchmarks/README.md) · [当时的 LIBERO-PRO 报告](https://github.com/AlvinAi96/Roz/blob/5f3f0123cb08907b2b3d003041862df6292ce4f3/docs/benchmarks/libero.md)。两轮分开归档，按基准名、版本和三位编号查找录像。

## 与上次评测对照

LIBERO-PRO 比较 [c198b64](https://github.com/AlvinAi96/Roz/commit/c198b6467029bb5d774f4a20c0d05ce03d42e5d9) → [7e4402d](https://github.com/AlvinAi96/Roz/commit/7e4402d70b84d738eb539f215380a8523ad34395)。其余三套比较 [d1d4120](https://github.com/AlvinAi96/Roz/commit/d1d41206aed76b02aab9bd4e5d56b907243ef810) → [c198b64](https://github.com/AlvinAi96/Roz/commit/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)。每行只比较相同任务、实际初态和指令，不跨版本合并成总分。

| 基准 | 通过数 / 题数 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 33 → 36 / 40 | 278.6 → 272.5（-2.2%） | 757,623 → 674,758（-10.9%） |
| [RoboTwin](robotwin.md) | 35 → 36 / 50 | 153.8 → 154.2（+0.3%） | 282,778 → 276,040（-2.4%） |
| [RoboDojo](robodojo.md) | 27 → 28 / 34 | 598.3 → 571.8（-4.4%） | 2,279,298 → 2,353,486（+3.3%） |
| [BEHAVIOR](behavior.md) | 10 → 10 / 10 | 431.3 → 395.7（-8.3%） | 439,262 → 354,046（-19.4%） |

### 两次都成功的任务

只比较两版均通过的同题，减少提前失败对时间和 Token 的影响。在线模型选择、网络和同机负载仍会影响耗时。

| 基准 | 回合 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 31 | 258.5 → 240.6（-6.9%） | 652,699 → 481,933（-26.2%） |
| [RoboTwin](robotwin.md) | 31 | 141.7 → 141.8（+0.1%） | 244,908 → 238,373（-2.7%） |
| [RoboDojo](robodojo.md) | 26 | 559.9 → 571.3（+2.0%） | 1,984,709 → 2,332,382（+17.5%） |
| [BEHAVIOR](behavior.md) | 10 | 431.3 → 395.7（-8.3%） | 439,262 → 354,046（-19.4%） |

<details>
<summary>逐题判分变化</summary>

| 基准 | 均通过 | 转通过 | 转失败 | 均失败 | p 值 |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 31 | 5 | 2 | 2 | 0.453 |
| RoboTwin | 31 | 5 | 4 | 10 | 1.000 |
| RoboDojo | 26 | 2 | 1 | 5 | 1.000 |
| BEHAVIOR | 10 | 0 | 0 | 0 | 1.000 |

p 值来自双侧精确 McNemar 检验，未校正多重比较。各初态只跑一次，开发时接触过部分样本，不能据此推断在其他初态上的收益。

</details>

## 用时与用量

每题从启动器放行算到进程退出，含环境加载、模型等待和清理。等待显卡、事后重放、核验和上传不计入。累计用时按回合相加。

| 有效回合 | 累计小时 | 输入 | 输出 | Token | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 3.03 | 26,922,807 | 67,509 | 26,990,316 | 20.22 |
| RoboTwin | 2.14 | 13,742,102 | 59,873 | 13,801,975 | 13.10 |
| RoboDojo | 5.40 | 79,896,500 | 122,038 | 80,018,538 | 53.08 |
| BEHAVIOR | 1.10 | 3,527,844 | 12,611 | 3,540,455 | 3.57 |

Token 为输入加输出，缓存输入已计入。[估价](../../src/roz/records/pricing.py)包含缓存折扣，未核对账单。

<details>
<summary>各套的中位数、P90 和最长回合</summary>

P90 取升序第 ⌈0.9 × 回合数⌉ 项。录像编号对应最高值。

| 耗时（秒） | 中位数 | P90 | 最高 | 视频 |
| --- | --- | --- | --- | --- |
| LIBERO-PRO | 215.6 | 401.3 | 690.7 | `020` |
| RoboTwin | 151.6 | 203.6 | 222.6 | `041` |
| RoboDojo | 516.1 | 885.6 | 1,081.1 | `005` |
| BEHAVIOR | 393.9 | 438.1 | 494.7 | `007` |

| Token | 中位数 | P90 | 最高 | 视频 |
| --- | --- | --- | --- | --- |
| LIBERO-PRO | 384,043 | 1,189,623 | 2,871,239 | `024` |
| RoboTwin | 257,579 | 438,770 | 562,802 | `041` |
| RoboDojo | 1,884,085 | 5,049,513 | 8,381,301 | `008` |
| BEHAVIOR | 366,003 | 456,859 | 539,926 | `002` |

</details>

<details>
<summary>一次请求可以执行几项操作</summary>

| 基准 | 单工具 | 批量查询 | 短程序 | 程序内操作 | 全部操作 |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 550 | 179 | 153 | 318 | 1,417 |
| RoboTwin | 860 | 25 | 27 | 61 | 1,087 |
| RoboDojo | 1,139 | 0 | 505 | 1,328 | 2,503 |
| BEHAVIOR | 182 | 0 | 1 | 2 | 194 |

前三项统计 `tool`、`batch`、`execute` 的请求数。后两项统计实际执行的操作。全部操作也包括观察和交给控制器的收尾动作。批量查询和短程序每次最多执行 6 项。

例如 [LIBERO-PRO 第 004 题](../architecture.md)的第 10 次请求先执行 `plan_motion`，再执行 `execute_joint_path`。程序只发一次，操作分别计数。

</details>

## 信息边界

按[检查清单](../development/information-access.md)核对本次 LIBERO-PRO 的 987 次外层回执和 567 张回传图像。只用当前观测、标定、机器人反馈和原始指令。检查未发现仿真判分或任务答案进入策略。封存后才用回放和判据分析失败。

本次只改 LIBERO-PRO 的提示、补拍建议和放置动作。四套仍共用[逐项执行器](../../src/roz/runtime/policy/operations.py)。[放置实现](../../src/roz/tools/action/single/closed_place.py)由 [LIBERO-PRO 控制入口](../../src/roz/benchmarks/libero/control.py)接入。

<details>
<summary>为什么沿用另外三套的结果</summary>

用新旧代码分别处理另外三套的同一批历史请求。固定图像和已有的公开回执，核对 9 组工具声明、提示和配置。共检查 2,944 次请求、3,784 项操作和 7,295 张图像，包含 533 段短程序。两版生成的操作、反馈内容和计数一致。

| 基准 | 回合 | 请求 | 操作 | 工具返回图 | 模型收到图 |
| --- | --- | --- | --- | --- | --- |
| RoboTwin | 50 | 1,027 | 1,087 | 689 | 655 |
| RoboDojo | 34 | 1,714 | 2,503 | 6,267 | 3,744 |
| BEHAVIOR | 10 | 203 | 194 | 339 | 336 |

7,295 张为逐项操作返回的图像。去掉 2,515 张中间图和 45 张未重复发送的图，模型实际收到 4,735 张。

这项检查覆盖已有轨迹上的代码行为。没有重新调用模型或仿真器，不能据此保证新抽样也产生相同动作。

</details>

## 失败回合怎么复核

| 基准 | 失败 | 执行未完成 | 疑似判据差异 | 证据待定 |
| --- | --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 4 | 2 | 2 | 0 |
| [RoboTwin](robotwin.md) | 14 | 5 | 8 | 1 |
| [RoboDojo](robodojo.md) | 6 | 5 | 1 | 0 |
| [BEHAVIOR](behavior.md) | 0 | 0 | 0 | 0 |

按[复核流程](../guides/evaluation.md#失败后怎么复核)对照录像、指令和终局记录。初步分类留待人工核对。录像中疑似符合指令的回合保留原分，不按隐藏判据调整策略。

## 复现实验

先看[环境安装](../guides/installation.md)。按各分报告的实测提交运行，核对模型、推理强度和权限。

本页共 **134 个实测回合**。LIBERO-PRO 40、RoboTwin 50、RoboDojo 34、[BEHAVIOR 10](behavior.md#复现)。BEHAVIOR 用 `formal --max-cases 10`，两项抓取各跑实例 1–5，实例 26 的自检不计分。

<details>
<summary>按实测版本重跑，保留当前分支</summary>

要复现表中成绩，在包含完整提交历史的仓库根目录执行以下命令，为两次评测各建一个独立目录。

```bash
# 检出 LIBERO-PRO 复测使用的版本。
git worktree add --detach ../Roz-libero-7e4402d 7e4402d70b84d738eb539f215380a8523ad34395

# 检出 RoboTwin、RoboDojo 和 BEHAVIOR 联测使用的版本。
git worktree add --detach ../Roz-other-c198b64 c198b6467029bb5d774f4a20c0d05ce03d42e5d9

# 对照 LIBERO-PRO 实测版本检查当前分支的差异，保留 Skill，跳过 README。
git diff --stat --exit-code 7e4402d70b84d738eb539f215380a8523ad34395 HEAD -- src configs scripts pyproject.toml ":(exclude)**/README.md"

# 列出两次实测之间变动的执行文件。
git diff --name-only c198b6467029bb5d774f4a20c0d05ce03d42e5d9 7e4402d70b84d738eb539f215380a8523ad34395 -- src configs scripts pyproject.toml ":(exclude)**/README.md"
```

在对应目录按分报告安装、运行，确认脚本和 Python 包都来自该目录。每次重跑使用新输出目录。第三条命令会列出当前分支的改动，包含工具和回放页的更新，发现差异时返回 `1`。查看旧回合时，可回到当前分支，按[回放指南](../guides/replay.md)读取已有记录。

</details>

<details><summary>导出清单并核对 SHA-256</summary>


默认清单列出 174 个回合，其中 BEHAVIOR 有 50 个。本次只跑其中前 10 个，因此导出时要去掉其余 40 个。以下命令不启动仿真或模型。

```bash
# 保留 BEHAVIOR 的前 10 个回合和其余三套的全部回合，将清单写入 plan.json。
PYTHONPATH=src python - <<'PY' > plan.json
import json
from scripts.benchmarks import inventory

plan = inventory()
plan["behavior"] = plan["behavior"][:10]
assert [(r["task"], r["seed"]) for r in plan["behavior"]] == [
    (task, seed) for seed in range(1, 6) for task in ("picking_up_trash", "turning_on_radio")
]
assert sum(map(len, plan.values())) == 134
print(json.dumps(plan, ensure_ascii=False, indent=2))
PY

# 计算清单的 SHA-256 摘要，与下方公布的值比对。
sha256sum plan.json
```

实测清单 SHA-256 为 `b3be29ce036509fa267f21ac7358baf76388ae50bcaece7ae4f4bfcc99f0cff2`。

</details>

## 与最早全量记录对照

[本次 LIBERO-PRO 对照](libero.md#与上次全量对照)包含历史同模型及首次全量数据。[其余三套的逐项对照与历史权限差异](https://github.com/AlvinAi96/Roz/blob/5f3f0123cb08907b2b3d003041862df6292ce4f3/docs/benchmarks/README.md#与最早全量记录对照)保留在原评测记录中。早期版本的可用信息或计时起点有变化，只作参考。
