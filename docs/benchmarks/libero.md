# LIBERO-PRO

[实验总览](README.md) · [环境与运行](../../scripts/libero/README.md) · [基准实现](../../src/roz/benchmarks/libero/README.md)

## 基准介绍

机器人要辨认目标物及相对位置，再按指令抓取、放置或操作家具。

[项目与评测配置](https://github.com/Zxy-MLlab/LIBERO-PRO) · [原始 LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)

| 项目 | 说明 |
|---|---|
| 硬件平台 | Franka Panda 单臂，平行夹爪，关节位置控制 |
| 仿真环境 | [LIBERO-PRO 运行版本](https://github.com/uynitsuj/LIBERO-PRO/tree/47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a)，robosuite 1.4.0，MuJoCo 3.3.0 |
| 可用观测 | 场景相机、腕部相机、深度、标定和关节读数 |
| 任务规模 | 本次选用空间、物体、目标、长程四组，每组 10 题 |

## 评测方法

**官方评测**　[官方方案](https://github.com/Zxy-MLlab/LIBERO-PRO)对物体外观、位置、指令语义、任务和环境施加可组合的扰动，观察同一策略在不同条件下的表现。总回合数取决于选定的扰动和初态。

**Roz 评测**　40 题各跑 1 次。四组交替，每题取一个预先固定的初态。

- **初态**　`seed` 是对应任务 `.pruned_init` 中的状态索引，范围 0–49。初态已经满足目标时不计分。
- **上限**　10,000 个控制步，128 次程序执行，5,400 秒。
- **判分**　按[任务原生判据](../../src/roz/benchmarks/libero/backend.py)核对终局。录像来自动作重放。

本次使用四组基础任务，未遍历五类扰动。结果仅供参考，不能代表完整泛化成绩。

[任务清单](../../configs/libero/tasks.json) · [预算与初态](../../configs/libero/run.json) · [允许的工具](../../configs/libero/tools.json)

## 任务清单

以下为锁定的评测计划。编号链接到任务配置。中文简写只供查阅，正式回合使用环境提供的原始指令。

| 编号 | 任务类型 | 任务指令简写 | 初态 |
|---|---|---|---|
| [001](../../configs/libero/tasks.json#L4) | 空间 | 把饼干盒旁的黑碗放到盘上 | 36 |
| [002](../../configs/libero/tasks.json#L10) | 物体 | 把巧克力布丁放进篮子 | 40 |
| [003](../../configs/libero/tasks.json#L16) | 目标 | 拉开最上层抽屉并放入碗 | 11 |
| [004](../../configs/libero/tasks.json#L22) | 长程 | 把白杯放到盘上，布丁放在盘右侧 | 35 |
| [005](../../configs/libero/tasks.json#L28) | 空间 | 把炉子上的黑碗放到盘上 | 3 |
| [006](../../configs/libero/tasks.json#L34) | 物体 | 把番茄酱放进篮子 | 27 |
| [007](../../configs/libero/tasks.json#L40) | 目标 | 把盘子推到炉子前 | 30 |
| [008](../../configs/libero/tasks.json#L46) | 长程 | 把两个摩卡壶放到炉子上 | 40 |
| [009](../../configs/libero/tasks.json#L52) | 空间 | 把饼干盒上的黑碗放到盘上 | 14 |
| [010](../../configs/libero/tasks.json#L58) | 物体 | 把牛奶放进篮子 | 0 |
| [011](../../configs/libero/tasks.json#L64) | 目标 | 把奶油奶酪放进碗里 | 16 |
| [012](../../configs/libero/tasks.json#L70) | 长程 | 打开炉子并放上摩卡壶 | 26 |
| [013](../../configs/libero/tasks.json#L76) | 空间 | 把木柜上层抽屉里的黑碗放到盘上 | 49 |
| [014](../../configs/libero/tasks.json#L82) | 物体 | 把烧烤酱放进篮子 | 19 |
| [015](../../configs/libero/tasks.json#L88) | 目标 | 打开炉子 | 28 |
| [016](../../configs/libero/tasks.json#L94) | 长程 | 把奶油奶酪盒和黄油放进篮子 | 27 |
| [017](../../configs/libero/tasks.json#L100) | 空间 | 把烤盅上的黑碗放到盘上 | 7 |
| [018](../../configs/libero/tasks.json#L106) | 物体 | 把橙汁放进篮子 | 2 |
| [019](../../configs/libero/tasks.json#L112) | 目标 | 把酒瓶放到柜顶 | 20 |
| [020](../../configs/libero/tasks.json#L118) | 长程 | 把字母汤和奶油奶酪盒放进篮子 | 36 |
| [021](../../configs/libero/tasks.json#L124) | 空间 | 把盘子与烤盅之间的黑碗放到盘上 | 7 |
| [022](../../configs/libero/tasks.json#L130) | 物体 | 把沙拉酱放进篮子 | 17 |
| [023](../../configs/libero/tasks.json#L136) | 目标 | 拉开柜子中层抽屉 | 9 |
| [024](../../configs/libero/tasks.json#L142) | 长程 | 把黄白杯放入微波炉并关门 | 25 |
| [025](../../configs/libero/tasks.json#L148) | 空间 | 把烤盅旁的黑碗放到盘上 | 22 |
| [026](../../configs/libero/tasks.json#L154) | 物体 | 把奶油奶酪放进篮子 | 33 |
| [027](../../configs/libero/tasks.json#L160) | 目标 | 把碗放到炉子上 | 16 |
| [028](../../configs/libero/tasks.json#L166) | 长程 | 把字母汤和番茄酱放进篮子 | 4 |
| [029](../../configs/libero/tasks.json#L172) | 空间 | 把木柜上的黑碗放到盘上 | 30 |
| [030](../../configs/libero/tasks.json#L178) | 物体 | 把番茄沙司放进篮子 | 11 |
| [031](../../configs/libero/tasks.json#L184) | 目标 | 把碗放到柜顶 | 32 |
| [032](../../configs/libero/tasks.json#L190) | 长程 | 把书放到收纳盒后格 | 18 |
| [033](../../configs/libero/tasks.json#L196) | 空间 | 把盘子旁的黑碗放到盘上 | 13 |
| [034](../../configs/libero/tasks.json#L202) | 物体 | 把黄油放进篮子 | 33 |
| [035](../../configs/libero/tasks.json#L208) | 目标 | 把酒瓶放到架上 | 11 |
| [036](../../configs/libero/tasks.json#L214) | 长程 | 把黑碗放入底层抽屉并关上 | 28 |
| [037](../../configs/libero/tasks.json#L220) | 空间 | 把桌面中央的黑碗放到盘上 | 37 |
| [038](../../configs/libero/tasks.json#L226) | 物体 | 把字母汤放进篮子 | 49 |
| [039](../../configs/libero/tasks.json#L232) | 目标 | 把碗放到盘上 | 15 |
| [040](../../configs/libero/tasks.json#L238) | 长程 | 白杯放在左盘，黄白杯放在右盘 | 47 |

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

**LIBERO-PRO 扰动测试**　Roz 在四组基础任务中各取 10 题，每题只用一个初态。下表另外改变了场景或指令。

| 方法 | 成功率 | 评测范围 |
|---|---:|---|
| OpenVLA / π₀.₅ | 0% / 13% | [ASPIRE 表 2](https://arxiv.org/html/2607.00272v1)，物体、目标、空间三组，各测位置和任务扰动 |
| CaP-Agent0 / ASPIRE | 18% / 72% | 同表。ASPIRE 使用留出的种子 1–50 |
| RPent / PyRUA-Lean | 83% / 94% | [表 2](https://arxiv.org/html/2610.01939v1)，四组扰动，40 题 × 5 个种子，均可调用 π₀.₅ |
| RPent / PyRUA-Lean | 74% / 82% | [表 3](https://arxiv.org/html/2610.01939v1)，同一批题，去掉 VLA 和操作指南 |

[PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean) 使用 GPT-6 Astra high。论文只在两种方法都成功的样本统计输入 Token。Roz 统计全部回合的输入和输出，不能直接算节省比例。

**标准 LIBERO**　[OpenVLA-OFT 论文表 I](https://arxiv.org/html/2502.19645v1)列出 OpenVLA 76.5%、π₀ 94.2%、OpenVLA-OFT 97.1%。OFT 每组 10 题 × 50 回合。另见 [RSS 2025](https://roboticsproceedings.org/rss21/p017.html)、[OFT 代码](https://github.com/moojink/openvla-oft)和 [X-VLA（ICLR 2026）](https://github.com/2toinf/X-VLA)公布的 98.1%。这些数字不能当作 PRO 扰动成绩。

## 复现

按[环境准备](../../scripts/libero/README.md)配置分割、逆解和开发记录目录。以下命令运行清单首题。每题使用新的 `OUT`。已有开发记录时，`DEV` 指向原目录。

```bash
export PYTHONPATH="$PWD/src:$PWD" ROZ_POLICY_MODE=hybrid
python -m scripts.benchmarks libero
DEV="${DEV:-$HOME/roz-runs/development}"
OUT="$HOME/roz-runs/libero-$(date +%s)"
mkdir -p "$DEV"
python scripts/libero/run.py --case spatial-06-36 --gpu 1 \
  --output "$OUT" --development-root "$DEV" --run
python scripts/libero/render.py --plan "$OUT/batch/plan.json" --out "$OUT/video"
```
