# 四套仿真评测

## 模块职责

查看本轮使用的代码、评测范围与成本。进入各基准报告可查指令、初态、录像编号、判定、同类项目和复现命令。

评测提交 [c198b64](https://github.com/AlvinAi96/Roz/tree/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)，使用 `gpt-6.3-astra`、`medium` 和混合执行。已核验 **134 / 134** 回合。

| 基准 | 范围 | 通过 | 首轮 | 平均秒 | 平均 Token |
| --- | --- | --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 四组各 10 题，各一初态 | 33/40（82.5%） | 33/40 | 278.6 | 757,623 |
| [RoboTwin](robotwin.md) | 50 题，各一 Clean 初态 | 36/50（72.0%） | 36/50 | 154.2 | 276,040 |
| [RoboDojo](robodojo.md) | Agent Track 34 题，布局 0 | 28/34（82.4%） | 28/34 | 571.8 | 2,353,486 |
| [BEHAVIOR](behavior.md) | 两项抓取，各 5 个实例 | 10/10（100.0%） | 10/10 | 395.7 | 354,046 |

按第一次有完整终局的回合计分。首轮通过数不含中断后的补测。保留所有有效失败，人工复核只作附注。录像与复现包私有保存，按基准名和三位编号定位。

四套任务和判据不同，成绩均为本地工程结果。开发时查看过部分同题的试跑。RoboDojo 未覆盖隐藏布局，BEHAVIOR 只测抓取子目标。各套与官方的差异见分报告。

## 与上次全量对照

左为 [上次评测](https://github.com/AlvinAi96/Roz/tree/d1d41206aed76b02aab9bd4e5d56b907243ef810)，右为本次。按题目、实际初态和指令配对，使用相同模型与推理强度。两版均从进程启动计时。合计行按回合等权，只描述这份清单。

| 基准 | 通过数 / 题数 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 35 → 33 / 40 | 285.6 → 278.6（-2.5%） | 923,418 → 757,623（-18.0%） |
| [RoboTwin](robotwin.md) | 35 → 36 / 50 | 153.8 → 154.2（+0.3%） | 282,778 → 276,040（-2.4%） |
| [RoboDojo](robodojo.md) | 27 → 28 / 34 | 598.3 → 571.8（-4.4%） | 2,279,298 → 2,353,486（+3.3%） |
| [BEHAVIOR](behavior.md) | 10 → 10 / 10 | 431.3 → 395.7（-8.3%） | 439,262 → 354,046（-19.4%） |
| 全部 | 107 → 107 / 134 | 326.6 → 315.3（-3.5%） | 992,271 → 952,731（-4.0%） |

### 两次都成功的任务

只比较两版均成功的同题，减少提前失败对开销的影响。单次运行仍受模型选择、网络和启动时间影响。

| 基准 | 回合 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 32 | 256.2 → 269.3（+5.1%） | 735,949 → 718,165（-2.4%） |
| [RoboTwin](robotwin.md) | 31 | 141.7 → 141.8（+0.1%） | 244,908 → 238,373（-2.7%） |
| [RoboDojo](robodojo.md) | 26 | 559.9 → 571.3（+2.0%） | 1,984,709 → 2,332,382（+17.5%） |
| [BEHAVIOR](behavior.md) | 10 | 431.3 → 395.7（-8.3%） | 439,262 → 354,046（-19.4%） |
| 全部 | 99 | 317.8 → 321.4（+1.1%） | 880,177 → 955,083（+8.5%） |

<details>
<summary>哪些基准转好或转差</summary>

| 基准 | 均通过 | 转通过 | 转失败 | 均失败 | p 值 |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 32 | 1 | 3 | 4 | 0.625 |
| RoboTwin | 31 | 5 | 4 | 10 | 1.000 |
| RoboDojo | 26 | 2 | 1 | 5 | 1.000 |
| BEHAVIOR | 10 | 0 | 0 | 0 | 1.000 |

每个实际初态只跑一次。p 值来自双侧精确 McNemar 检验，基于转通过和转失败的数量，未校正多重比较。任务共享环境，开发也接触过部分样本。这里用于描述本次配对结果，不能据此推断未见布局的收益。

</details>

## 用时与用量

每题从启动器放行算到进程退出，含环境加载、模型等待和清理。启动前等显卡、结束后导出录像、校验与上传都不计入单题耗时。

上海时间 12-28 23:18 至 12-29 10:05，首尾相隔 10.77 小时。其中有评测进程的时间为 8.50 小时，最多同时跑 2 题。其余 2.27 小时包括等待资源与批次间隔。下表累计用时按回合相加，并发运行的时间会分别计入。

BEHAVIOR 每次只跑一题，部分回合运行时同机另有训练。最后 5 回合根据实测峰值逐卡检查副卡余量，并在运行中监测。评测程序、模型、预算和判据保持一致。启动耗时可能受同机负载影响。

| 有效回合 | 累计小时 | 输入 | 输出 | Token | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 3.10 | 30,229,977 | 74,948 | 30,304,925 | 21.39 |
| RoboTwin | 2.14 | 13,742,102 | 59,873 | 13,801,975 | 13.10 |
| RoboDojo | 5.40 | 79,896,500 | 122,038 | 80,018,538 | 53.08 |
| BEHAVIOR | 1.10 | 3,527,844 | 12,611 | 3,540,455 | 3.57 |
| 合计 | 11.74 | 127,396,423 | 269,470 | 127,665,893 | 91.14 |

Token 为输入加输出，含缓存。费用按[每次请求的价格](../../src/roz/records/pricing.py)估算，已计入缓存折扣，未经账单核对。表中不含中断。

<details>
<summary>每套的中位数、P90 和最长回合</summary>

P90 使用向上取整的第 90 百分位。最高值后的编号对应本套录像。

| 耗时（秒） | 中位数 | P90 | 最高 | 视频 |
| --- | --- | --- | --- | --- |
| LIBERO-PRO | 266.9 | 371.1 | 563.8 | `003` |
| RoboTwin | 151.6 | 203.6 | 222.6 | `041` |
| RoboDojo | 516.1 | 885.6 | 1,081.1 | `005` |
| BEHAVIOR | 393.9 | 438.1 | 494.7 | `007` |

| Token | 中位数 | P90 | 最高 | 视频 |
| --- | --- | --- | --- | --- |
| LIBERO-PRO | 737,774 | 1,304,604 | 2,301,726 | `003` |
| RoboTwin | 257,579 | 438,770 | 562,802 | `041` |
| RoboDojo | 1,884,085 | 5,049,513 | 8,381,301 | `008` |
| BEHAVIOR | 366,003 | 456,859 | 539,926 | `002` |

</details>

<details>
<summary>一次请求执行了几项操作</summary>

前三列数字是请求次数，后两列是实际调用次数。逐项对照操作日志和公开回执，按同一请求号归组。

| 基准 | 单工具 | 批量查询 | 短程序 | 程序内操作 | 全部操作 |
| --- | --- | --- | --- | --- | --- |
| LIBERO-PRO | 709 | 175 | 177 | 360 | 1,565 |
| RoboTwin | 860 | 25 | 27 | 61 | 1,087 |
| RoboDojo | 1,139 | 0 | 505 | 1,328 | 2,503 |
| BEHAVIOR | 182 | 0 | 1 | 2 | 194 |

单工具对应 `tool`，批量查询对应 `batch`，短程序对应 `execute`。后两者每次最多执行 6 项。全部操作也统计观察和实际调用控制器的结束请求。一次操作可以跨多个仿真步。

例如 LIBERO-PRO `004` 的第 13 次请求是一段程序，实际执行了 2 项操作，依次为 `plan_motion` → `execute_joint_path`。

</details>

## 信息边界

按[检查清单](../development/information-access.md)核对 134 回合、4,113 次外层回执和 5,412 张回传图像。对照调用、文本与图像摘要，追查与评分或权限同名的字段。`score` 在感知回执中代表分割候选置信度。没有发现把仿真判分或任务答案交给策略的路径。

封存后的回放、截图和评分只用于验收。检查没有复演模型内部推理，也不能排除所有隐式线索。

<details>
<summary>统一执行器后，如何检查对其他基准的影响</summary>

四套基准共用[逐项执行器](../../src/roz/runtime/policy/operations.py)。对照[合并前](https://github.com/AlvinAi96/Roz/tree/ae262a373540263d308f4c84ce8a9e4d90fc5c81)和[本次评测提交](https://github.com/AlvinAi96/Roz/tree/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)，先检查另外三套基准的 9 组工具声明与指引，覆盖混合、只用工具和只用程序三种模式。

固定 RoboTwin、RoboDojo 各 13 个回合和 BEHAVIOR 10 个回合的请求与环境反馈。离线重放 1,228 次请求，含 250 个短程序，核对 1,517 项操作和 3,105 张图像。两版下发的参数、回执和计数一致。

回放只能验证已有输入。正式评测从初态重新运行，以上 36 个回合不计分。[自动化测试](../../tests/README.md)合计 579 项通过，含专用环境补跑的 27 项。

</details>

## 复现实验

评测使用标准服务，未请求 Fast。每个回合新建模型会话，从指定初态运行。检查点、开发试跑和历史成功轨迹均不计入本次成绩。

<details>
<summary>核对评测代码</summary>

本次只统计统一执行入口后的实跑。改动前已结束的回合另存，没有并入本表。交付时逐文件核对了源码、配置、Skill 和运行脚本。

在含有评测提交的仓库根目录执行。跳过 README，保留所有 Skill。没有输出且退出码为 0 表示执行文件相同。

```bash
git diff --exit-code c198b6467029bb5d774f4a20c0d05ce03d42e5d9 HEAD -- src configs scripts pyproject.toml ":(exclude)**/README.md"
```

</details>

在仓库根目录运行 `PYTHONPATH=src python -m scripts.benchmarks --json` 可列出所有标准任务。BEHAVIOR 只取前 10 回合，其余三套全跑。先按[安装说明](../guides/installation.md)准备环境，再看各套报告的复现命令。

<details><summary>导出本次清单并核对 SHA-256</summary>

四套标准清单共 174 个回合。下列命令在仓库根目录导出本次 134 个回合的清单，不启动仿真或模型。

```bash
# 保留 BEHAVIOR 的前 10 个回合和其余三套的全部回合，将清单写入 plan.json。
PYTHONPATH=src python - <<'PY' > plan.json
import json
from scripts.benchmarks import inventory

plan = inventory()
plan["behavior"] = plan["behavior"][:10]
assert sum(map(len, plan.values())) == 134
print(json.dumps(plan, ensure_ascii=False, indent=2))
PY

# 计算清单的 SHA-256 摘要，与下方公布的值比对。
sha256sum plan.json
```

清单 SHA-256 为 `b3be29ce036509fa267f21ac7358baf76388ae50bcaece7ae4f4bfcc99f0cff2`。执行时仍需按各套说明启动，BEHAVIOR 使用 `formal --max-cases 10`。

</details>

## 失败回合怎么复核

| 基准 | 失败 | 执行未完成 | 疑似判据差异 | 证据待定 |
| --- | --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 7 | 0 | 7 | 0 |
| [RoboTwin](robotwin.md) | 14 | 5 | 8 | 1 |
| [RoboDojo](robodojo.md) | 6 | 5 | 1 | 0 |
| [BEHAVIOR](behavior.md) | 0 | 0 | 0 | 0 |

按[复核流程](../guides/evaluation.md#失败后怎么复核)对照录像、指令和终局记录。以上为初步分类，均待人工复核。疑似已满足指令的回合保留原分，不为隐藏判据修改策略。

## 与最早全量记录对照

旧记录缺少统一的启动器耗时，改用两版都有的回合内部计时。LIBERO-PRO 最早使用 GPT-6.2 Sol high，另列同模型 Astra medium。BEHAVIOR 只取相同实例。

| 基准 | 通过数 / 题数 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 35 → 33 / 40 | 357.4 → 214.1（-40.1%） | 2,325,831 → 757,623（-67.4%） |
| [RoboTwin](robotwin.md) | 40 → 36 / 50 | 132.3 → 120.4（-9.0%） | 552,578 → 276,040（-50.0%） |
| [RoboDojo](robodojo.md) | 30 → 28 / 34 | 701.9 → 570.4（-18.7%） | 3,149,449 → 2,353,486（-25.3%） |
| [BEHAVIOR](behavior.md) | 10 → 10 / 10 | 442.1 → 391.7（-11.4%） | 443,720 → 354,046（-20.2%） |
| 全部 | 115 → 107 / 134 | 367.1 → 282.8（-23.0%） | 1,732,691 → 952,731（-45.0%） |
| [LIBERO-PRO](libero.md) 同模型 | 37 → 33 / 40 | 206.9 → 214.1（+3.5%） | 699,542 → 757,623（+8.3%） |

<details>
<summary>最早全量中两次都通过的题</summary>

| 基准 | 回合 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| [LIBERO-PRO](libero.md) | 31 | 328.5 → 204.7（-37.7%） | 2,093,167 → 720,027（-65.6%） |
| [RoboTwin](robotwin.md) | 32 | 112.8 → 108.7（-3.6%） | 392,368 → 236,574（-39.7%） |
| [RoboDojo](robodojo.md) | 28 | 699.1 → 560.4（-19.8%） | 2,954,006 → 2,263,280（-23.4%） |
| [BEHAVIOR](behavior.md) | 10 | 442.1 → 391.7（-11.4%） | 443,720 → 354,046（-20.2%） |
| 全部 | 101 | 374.2 → 291.4（-22.1%） | 1,629,637 → 958,450（-41.2%） |
| [LIBERO-PRO](libero.md) 同模型 | 33 | 198.8 → 203.7（+2.5%） | 631,348 → 707,997（+12.1%） |

</details>

<details>
<summary>旧版信息权限与记录来源</summary>

### 历史版本能使用哪些信息

| 基准 | 历史设置 | 本次设置 |
| --- | --- | --- |
| LIBERO-PRO | [首次全量](https://github.com/AlvinAi96/Roz/blob/8c4a862d1b73d7bd2a8c8ce39ff58390a20fabd4/artifacts/acceptance/libero-pro-40/results.json)合并三个版本，模型也不同 | 单一版本，另列相同模型和推理强度的历史成绩 |
| RoboTwin | [旧控制器](https://github.com/AlvinAi96/Roz/blob/65600db9072c495c784dc96b41df7e19b61237ef/src/roz_dual/backend.py#L158)可按仿真器成功标记提前停止 | 模型结束或步数用尽后独立判分 |
| RoboDojo | [旧提示](https://github.com/AlvinAi96/Roz/blob/a3546937fefca18143db31dc9a20c367d97beebd/scripts/robodojo/joint/planner.py#L23-L24)给出桌高，可按假定高度测量单点 | 用多视角对应点测量，腕部相机按关节角和安装标定计算 |
| BEHAVIOR | [旧规划器](https://github.com/AlvinAi96/Roz/blob/a1110fe97453a3ad7a8a3f50e637fddcf6dce905/scripts/behavior/README.md#L17)可用场景碰撞信息 | 手臂按本体和实测关节规划，底盘按已发指令估计位移 |

规划器可以使用的信息和模型直接看到的内容分开核对。可用信息减少后，机器人可能需要多次观察或纠正动作。现有记录未单独控制这些变量，不能据此算出取消某项信息的代价。

[LIBERO-PRO 8c4a862](https://github.com/AlvinAi96/Roz/blob/8c4a862d1b73d7bd2a8c8ce39ff58390a20fabd4/artifacts/acceptance/libero-pro-40/results.json) · [RoboTwin 65600db](https://github.com/AlvinAi96/Roz/blob/65600db9072c495c784dc96b41df7e19b61237ef/artifacts/acceptance/robotwin-clean-50/results.json) · [RoboDojo f304146](https://github.com/AlvinAi96/Roz/blob/f304146da355d62c65055818f43de60cdffbc763/artifacts/acceptance/robodojo-34/results.json) · [BEHAVIOR 6fd140c](https://github.com/AlvinAi96/Roz/blob/6fd140c490bb2b022e08b5404611f73ffc9638ff/artifacts/acceptance/behavior-pickup/audit.csv) · [LIBERO-PRO 同模型 8254183](https://github.com/AlvinAi96/Roz/blob/8254183133598e17ecd667a6f5e4642dd87ef7d2/artifacts/acceptance/libero-pro-40/latest.json)

</details>
