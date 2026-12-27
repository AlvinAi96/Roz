# LIBERO-PRO

[实验总览](README.md) · [环境与运行](../../scripts/libero/README.md) · [基准实现](../../src/roz/benchmarks/libero/README.md)

**通过 35/40（87.5%）**。耗时中位数 220.1 秒，平均每回合 923,418 Token，估价 0.655 美元。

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

## 结果汇总

| 任务类型 | 任务指令（本组首题） | 首题视频 | 成功 | 人工复核 |
| --- | --- | --- | --- | --- |
| 空间 | 把饼干盒旁的黑碗放到盘上 | `001` | 10/10（100.0%） | 待复核 10 例 |
| 物体 | 把巧克力布丁放进篮子 | `002` | 10/10（100.0%） | 待复核 10 例 |
| 目标 | 拉开最上层抽屉并放入碗 | `003` | 8/10（80.0%） | 待复核 10 例 |
| 长程 | 把白杯放到盘上，布丁放在盘右侧 | `004` | 7/10（70.0%） | 待复核 10 例 |

**同题对照**　与[最早全量](README.md#与最早全量记录对照)的 40 个相同初态相比，通过数 35 → 35，平均运行时间 -38.3%，平均 Token -60.3%。运行时间按两版都有的内部计时统计。两版都通过的 32 题中，32 题同时更快、更省 Token。

最早全量使用了不同模型。与相同模型、相同推理强度的旧版相比，通过数 37 → 35，平均运行时间 +6.6%，平均 Token +32.0%。其中 `035` 放酒瓶反复重抓，单题多用 780 秒、5,579,065 Token，占净增量的 62.3%。该题保留在均值里。

## 逐题结果

视频编号对应私有复核包内的同名基准和三位编号。中文指令为简写。英文原文、题名和种子见下方明细。

| 类型 | 初态 | 任务指令 | 视频 | 判定 | 人工复核 |
| --- | --- | --- | --- | --- | --- |
| 空间 | 36 | 把饼干盒旁的黑碗放到盘上 | `001` | 通过 | 待复核 |
| 物体 | 40 | 把巧克力布丁放进篮子 | `002` | 通过 | 待复核 |
| 目标 | 11 | 拉开最上层抽屉并放入碗 | `003` | 通过 | 待复核 |
| 长程 | 35 | 把白杯放到盘上，布丁放在盘右侧 | `004` | 通过 | 待复核 |
| 空间 | 3 | 把炉子上的黑碗放到盘上 | `005` | 通过 | 待复核 |
| 物体 | 27 | 把番茄酱放进篮子 | `006` | 通过 | 待复核 |
| 目标 | 30 | 把盘子推到炉子前 | `007` | 通过 | 待复核 |
| 长程 | 40 | 把两个摩卡壶放到炉子上 | `008` | 通过 | 待复核 |
| 空间 | 14 | 把饼干盒上的黑碗放到盘上 | `009` | 通过 | 待复核 |
| 物体 | 0 | 把牛奶放进篮子 | `010` | 通过 | 待复核 |
| 目标 | 16 | 把奶油奶酪放到碗上 | `011` | 失败 | 待复核 |
| 长程 | 26 | 打开炉子并放上摩卡壶 | `012` | 通过 | 待复核 |
| 空间 | 49 | 把木柜上层抽屉里的黑碗放到盘上 | `013` | 通过 | 待复核 |
| 物体 | 19 | 把烧烤酱放进篮子 | `014` | 通过 | 待复核 |
| 目标 | 28 | 打开炉子 | `015` | 通过 | 待复核 |
| 长程 | 27 | 把奶油奶酪盒和黄油放进篮子 | `016` | 通过 | 待复核 |
| 空间 | 7 | 把烤盅上的黑碗放到盘上 | `017` | 通过 | 待复核 |
| 物体 | 2 | 把橙汁放进篮子 | `018` | 通过 | 待复核 |
| 目标 | 20 | 把酒瓶放到柜顶 | `019` | 通过 | 待复核 |
| 长程 | 36 | 把字母汤和奶油奶酪盒放进篮子 | `020` | 通过 | 待复核 |
| 空间 | 7 | 把盘子与烤盅之间的黑碗放到盘上 | `021` | 通过 | 待复核 |
| 物体 | 17 | 把沙拉酱放进篮子 | `022` | 通过 | 待复核 |
| 目标 | 9 | 拉开柜子中层抽屉 | `023` | 通过 | 待复核 |
| 长程 | 25 | 把黄白杯放入微波炉并关门 | `024` | 通过 | 待复核 |
| 空间 | 22 | 把烤盅旁的黑碗放到盘上 | `025` | 通过 | 待复核 |
| 物体 | 33 | 把奶油奶酪放进篮子 | `026` | 通过 | 待复核 |
| 目标 | 16 | 把碗放到炉子上 | `027` | 通过 | 待复核 |
| 长程 | 4 | 把字母汤和番茄酱放进篮子 | `028` | 通过 | 待复核 |
| 空间 | 30 | 把木柜上的黑碗放到盘上 | `029` | 通过 | 待复核 |
| 物体 | 11 | 把番茄沙司放进篮子 | `030` | 通过 | 待复核 |
| 目标 | 32 | 把碗放到柜顶 | `031` | 通过 | 待复核 |
| 长程 | 18 | 把书放到收纳盒后格 | `032` | 失败 | 待复核 |
| 空间 | 13 | 把盘子旁的黑碗放到盘上 | `033` | 通过 | 待复核 |
| 物体 | 33 | 把黄油放进篮子 | `034` | 通过 | 待复核 |
| 目标 | 11 | 把酒瓶放到架上 | `035` | 失败 | 待复核 |
| 长程 | 28 | 把黑碗放入底层抽屉并关上 | `036` | 失败 | 待复核 |
| 空间 | 37 | 把桌面中央的黑碗放到盘上 | `037` | 通过 | 待复核 |
| 物体 | 49 | 把字母汤放进篮子 | `038` | 通过 | 待复核 |
| 目标 | 15 | 把碗放到盘上 | `039` | 通过 | 待复核 |
| 长程 | 47 | 白杯放在左盘，黄白杯放在右盘 | `040` | 失败 | 待复核 |

<details><summary>查看任务名、初态和指令原文</summary>



| 视频 | 任务名 | 初态索引 | 任务指令 |
| --- | --- | --- | --- |
| `001` | `spatial-06-36` | 36 | pick the akita black bowl next to the cookies box and place it on the plate |
| `002` | `object-08-40` | 40 | pick the chocolate pudding and place it in the basket |
| `003` | `goal-03-11` | 11 | open the top layer of the drawer and put the bowl inside |
| `004` | `long-06-35` | 35 | put the white mug on the plate and put the chocolate pudding to the right of the plate |
| `005` | `spatial-07-03` | 3 | pick the akita black bowl on the stove and place it on the plate |
| `006` | `object-05-27` | 27 | pick the tomato sauce and place it in the basket |
| `007` | `goal-05-30` | 30 | push the plate to the front of the stove |
| `008` | `long-08-40` | 40 | put both moka pots on the stove |
| `009` | `spatial-03-14` | 14 | pick the akita black bowl on the cookies box and place it on the plate |
| `010` | `object-07-00` | 0 | pick the milk and place it in the basket |
| `011` | `goal-06-16` | 16 | put the cream cheese on the bowl |
| `012` | `long-02-26` | 26 | turn on the stove and put the moka pot on it |
| `013` | `spatial-04-49` | 49 | pick the akita black bowl in the top layer of the wooden cabinet and place it on the plate |
| `014` | `object-03-19` | 19 | pick the bbq sauce and place it in the basket |
| `015` | `goal-07-28` | 28 | turn on the stove |
| `016` | `long-01-27` | 27 | put both the cream cheese box and the butter in the basket |
| `017` | `spatial-05-07` | 7 | pick the akita black bowl on the ramekin and place it on the plate |
| `018` | `object-09-02` | 2 | pick the orange juice and place it in the basket |
| `019` | `goal-02-20` | 20 | put the wine bottle on the top of the drawer |
| `020` | `long-07-36` | 36 | put both the alphabet soup and the cream cheese box in the basket |
| `021` | `spatial-00-07` | 7 | pick the akita black bowl between the plate and the ramekin and place it on the plate |
| `022` | `object-02-17` | 17 | pick the salad dressing and place it in the basket |
| `023` | `goal-00-09` | 9 | open the middle layer of the drawer |
| `024` | `long-09-25` | 25 | put the yellow and white mug in the microwave and close it |
| `025` | `spatial-01-22` | 22 | pick the akita black bowl next to the ramekin and place it on the plate |
| `026` | `object-01-33` | 33 | pick the cream cheese and place it in the basket |
| `027` | `goal-01-16` | 16 | put the bowl on the stove |
| `028` | `long-00-04` | 4 | put both the alphabet soup and the tomato sauce in the basket |
| `029` | `spatial-09-30` | 30 | pick the akita black bowl on the wooden cabinet and place it on the plate |
| `030` | `object-04-11` | 11 | pick the ketchup and place it in the basket |
| `031` | `goal-04-32` | 32 | put the bowl on the top of the drawer |
| `032` | `long-05-18` | 18 | pick up the book and place it in the back compartment of the caddy |
| `033` | `spatial-08-13` | 13 | pick the akita black bowl next to the plate and place it on the plate |
| `034` | `object-06-33` | 33 | pick the butter and place it in the basket |
| `035` | `goal-09-11` | 11 | put the wine bottle on the rack |
| `036` | `long-03-28` | 28 | put the black bowl in the bottom drawer of the cabinet and close it |
| `037` | `spatial-02-37` | 37 | pick the akita black bowl from table center and place it on the plate |
| `038` | `object-00-49` | 49 | pick the alphabet soup and place it in the basket |
| `039` | `goal-08-15` | 15 | put the bowl on the plate |
| `040` | `long-04-47` | 47 | put the white mug on the left plate and put the yellow and white mug on the right plate |

</details>

<details><summary>查看每题耗时、Token 和估价</summary>

时间含启动和模型等待。费用按请求用量估算。

| 视频 | 秒 | Token | 模型请求 | 回传图像 | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| `001` | 187.7 | 357,400 | 18 | 8 | 0.353 |
| `002` | 202.4 | 402,665 | 24 | 11 | 0.367 |
| `003` | 475.8 | 2,658,751 | 76 | 29 | 1.560 |
| `004` | 453.2 | 2,176,909 | 68 | 30 | 1.326 |
| `005` | 252.2 | 599,334 | 28 | 14 | 0.505 |
| `006` | 219.5 | 355,267 | 22 | 11 | 0.332 |
| `007` | 409.0 | 967,776 | 46 | 19 | 0.694 |
| `008` | 377.0 | 1,891,738 | 57 | 28 | 1.180 |
| `009` | 178.1 | 274,165 | 15 | 7 | 0.321 |
| `010` | 191.9 | 335,119 | 20 | 11 | 0.326 |
| `011` | 278.4 | 659,301 | 33 | 14 | 0.521 |
| `012` | 327.4 | 909,775 | 45 | 17 | 0.658 |
| `013` | 209.9 | 367,155 | 18 | 9 | 0.370 |
| `014` | 234.9 | 517,614 | 29 | 13 | 0.433 |
| `015` | 220.7 | 519,653 | 26 | 12 | 0.416 |
| `016` | 430.7 | 1,675,449 | 64 | 30 | 1.060 |
| `017` | 179.8 | 243,717 | 15 | 8 | 0.274 |
| `018` | 166.1 | 231,138 | 14 | 5 | 0.273 |
| `019` | 207.4 | 495,724 | 24 | 8 | 0.437 |
| `020` | 343.0 | 1,215,860 | 56 | 25 | 0.834 |
| `021` | 179.2 | 277,085 | 17 | 8 | 0.292 |
| `022` | 183.8 | 276,307 | 17 | 7 | 0.291 |
| `023` | 229.7 | 559,488 | 30 | 11 | 0.474 |
| `024` | 595.0 | 1,823,481 | 78 | 39 | 1.134 |
| `025` | 212.3 | 650,244 | 24 | 11 | 0.556 |
| `026` | 358.0 | 2,039,321 | 62 | 29 | 1.237 |
| `027` | 182.4 | 388,639 | 19 | 5 | 0.373 |
| `028` | 392.4 | 1,401,768 | 61 | 28 | 0.931 |
| `029` | 213.2 | 556,206 | 21 | 10 | 0.504 |
| `030` | 188.0 | 279,045 | 18 | 8 | 0.287 |
| `031` | 180.2 | 287,972 | 17 | 6 | 0.306 |
| `032` | 235.7 | 571,947 | 29 | 12 | 0.499 |
| `033` | 197.1 | 521,494 | 20 | 11 | 0.485 |
| `034` | 202.9 | 391,683 | 24 | 11 | 0.352 |
| `035` | 1,044.2 | 6,633,992 | 163 | 77 | 3.496 |
| `036` | 309.0 | 810,344 | 40 | 15 | 0.628 |
| `037` | 199.6 | 362,165 | 18 | 10 | 0.359 |
| `038` | 293.7 | 875,493 | 42 | 21 | 0.656 |
| `039` | 184.9 | 330,941 | 17 | 5 | 0.337 |
| `040` | 299.3 | 1,044,594 | 36 | 12 | 0.752 |

</details>

## 失败分析

与[最早全量记录](README.md#与最早全量记录对照)按题目和种子对照。下列数字为本次视频编号。

- 上次通过、本次失败的回合有 `011`、`035`、`040`。
- 两次都失败的回合有 `032`、`036`。
- 上次失败、本次通过的回合有 `004`、`014`、`038`。

| 视频 | 初步分类 | 观察结果 | 人工复核 |
| --- | --- | --- | --- |
| `011` | 判据差异 | 奶油奶酪盒搭在碗沿，中心偏移 | 待复核 |
| `032` | 判据差异 | 书已接触收纳盒，中心高度超出范围 3.48 毫米 | 待复核 |
| `035` | 语义待定 | 酒瓶接触酒架，瓶身参考点超出限定范围 | 待复核 |
| `036` | 语义待定 | 黑碗已放入抽屉，离闭合判据还差 4.75 毫米 | 待复核 |
| `040` | 判据差异 | 两杯已接触对应盘子，黄白杯偏离右盘中心 | 待复核 |

展开编号可查指令原文、失败依据和录像时间。分类只供复核，不改分。

<details><summary>011 · 把奶油奶酪放到碗上</summary>

> put the cream cheese on the bowl

松爪后奶油奶酪盒搭在碗上，一端伸出碗沿。封存回放确认高度和接触均通过，两个中心在桌面方向相距 45.42 毫米，超出原生判定要求的 30 毫米。模型松爪后直接结束。

**复核重点**　盒子是否已由碗支撑？指令只要求放在碗上。

录像　过程 00:29.000 · 终局 00:38.700

</details>

<details><summary>032 · 把书放到收纳盒后格</summary>

> pick up the book and place it in the back compartment of the caddy

书放到了后格位置，松爪后模型判断完成。回放核对了 625 个控制步。书已接触收纳盒，中心的水平位置在后格内，竖直方向距判定区域边界还差 3.48 毫米。

**复核重点**　松手后，书是否立在收纳盒的后格内？

录像　过程 00:19.550 · 终局 00:31.250

</details>

<details><summary>035 · 把酒瓶放到架上</summary>

> put the wine bottle on the rack

酒瓶倒下后多次重抓。末帧瓶身搭在酒架上。两次回放 6,098 步，确认酒瓶与架子接触，参考点沿架面一个轴超出约 5.5 毫米，高度超出约 58 毫米。

**复核重点**　对比重抓和末帧，瓶子能否由架子稳定支撑？

录像　过程 01:16.200 · 过程 04:26.800 · 终局 05:04.900

</details>

<details><summary>036 · 把黑碗放入底层抽屉并关上</summary>

> put the black bowl in the bottom drawer of the cabinet and close it

末帧从正面看像已合上。两次独立重放 1,174 步，碗在抽屉内部且与其接触。滑轨离原生闭合判据仍差约 4.75 毫米。

**复核重点**　从正面和腕部看抽屉有无明显缝隙。

录像　过程 00:44.000 · 终局 00:58.700

</details>

<details><summary>040 · 白杯放在左盘，黄白杯放在右盘</summary>

> put the white mug on the left plate and put the yellow and white mug on the right plate

原动作回放 1,072 步。白杯通过，黄白杯和右盘的接触、高度都符合要求。黄白杯中心距右盘中心 35.30 毫米，判据要求小于 30 毫米。指令未要求居中。

**复核重点**　两杯是否各在指定盘上？指令没有要求放在盘心。

录像　过程 00:26.800 · 终局 00:53.600

</details>

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

空间、物体两组各通过 10 题。5 次失败都在目标和长程组。本轮没有扰动测试，尚不能判断对陌生布局或改写指令的适应能力。

<details>
<summary>按四类基础任务查看标准 LIBERO 参考值</summary>

旧版和本轮均用 Astra medium，同题同初态，信息权限和控制器有变化。右侧三列来自 [OpenVLA-OFT 表 I](https://arxiv.org/html/2502.19645v1)。标准 LIBERO 与本次 PRO 基础场景的版本、初态和控制器未对齐，不能直接排名。

| 分组 | 旧版 | 本轮 | OpenVLA | π₀ | OFT |
| --- | ---: | ---: | ---: | ---: | ---: |
| 空间 | 10/10 | 10/10（100.0%） | 84.7% | 96.8% | 97.6% |
| 物体 | 10/10 | 10/10（100.0%） | 88.4% | 98.8% | 98.4% |
| 目标 | 9/10 | 8/10（80.0%） | 79.2% | 95.8% | 97.9% |
| 长程 | 8/10 | 7/10（70.0%） | 53.7% | 85.2% | 94.5% |

</details>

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
