# LIBERO-PRO · GPT-6.3 Astra medium · 40 题

**2026-12-20，原生通过 37/40（92.5%）。** 四个套件各选 10 题，每题一个指定初态。一次冻结计划覆盖全部 40 题，全部完成并通过协议核验。没有按历史成败替换任何一题。

[双视角回放](libero-pro-40/replay/index.html) · [逐题结果](libero-pro-40/latest.json) · [Token](libero-pro-40/tokens.json) · [逐请求用量](libero-pro-40/requests.csv) · [运行说明](../../README.md#实际跑-libero-pro-benchmark)

| 套件 | 原生通过 | 成功率 | 秒/题 | Token/题 | 缓存输入/题 | 非缓存输入/题 | 输出/题 | 估价/题 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Spatial | 10/10 | 100% | 144.54 | 453,626 | 422,714 | 29,711 | 1,201 | $0.45 |
| Object | 10/10 | 100% | 156.32 | 533,290 | 501,196 | 30,808 | 1,286 | $0.50 |
| Goal | 9/10 | 90% | 207.73 | 835,284 | 797,228 | 36,081 | 1,974 | $0.69 |
| Long | 8/10 | 80% | 319.15 | 975,968 | 942,034 | 31,057 | 2,877 | $0.74 |
| 总体 | 37/40 | 92.5% | 206.94 | 699,542 | 665,793 | 31,914 | 1,835 | $0.60 |

## 如何解读

Spatial 和 Object 在所选初态下全部通过。Goal 有 1 题失败，Long 有 2 题失败。三道失败题为 [推盘子](libero-pro-40/replay/videos/goal-05-30.mp4)、[放书](libero-pro-40/replay/videos/long-05-18.mp4) 和 [分放两个杯子](libero-pro-40/replay/videos/long-04-47.mp4)。回放页的个人标注只留在浏览器中，不覆盖原生判定。

与[历史跨版本合并表](libero-pro-40-history.md)相比，原生总数相同，逐题判定有 4 处变化。long-06-35 与 long-03-28 从失败转为通过，goal-05-30 与 long-04-47 从通过转为失败。long-05-18 两批都失败。旧表的人工复核结论仅适用于当时的录像。单初态结果不能代表跨初态稳定性，也无法单独归因于模型变化。

## 版本与用量

- Roz C2、公开 RGB-D、SAM 3、CPU PyRoki。[Astra 配置](libero-pro-40/astra.json)固定模型、推理档位、运行摘要和预算。每题独立会话，未恢复检查点。四个并行槽使用 GPU 0–3。此前有一份计划在运行指纹检查时停止，未纳入成绩。
- [任务与初态](libero-pro-40/tasks.json)取每条的 `case` 字段，历史分组标签仅供旧实验使用。Long 对应 libero_10。计划 ID 为 `90017aa7b30f498c721ce2d8e252a20a2184ab490afe0753b06611b697cc20fb`。
- 40 题共 299 段程序、36,671 个已确认动作、1,084 次计量请求、27,981,677 Token。各题耗时累计 8,277.51 秒，至少一个用例在运行的时间合计 3,207.62 秒。平均耗时按前者除以 40，包含失败题。
- [计价脚本](../../scripts/astra_cost.py)逐请求核算，未触发长上下文档位。按实验时每百万 Token 缓存输入 0.40、非缓存输入 8、输出 40 美元估算，总计 **23.80 美元**。各列独立取整，金额仅作等效估算。
- [启动器](libero-pro-40/reproduce.py)的 `astra` 入口在独立源码副本应用[用量采集补丁](libero-pro-40/astra-usage.patch)。历史 `current` 入口仍读取旧版 Sol 配置，以兼容旧批次。仅查看存档时运行 `python3 artifacts/acceptance/libero-pro-40/check_latest.py`，无需 GPU 或登录。

## 40 题明细

| 任务编号 | 目标简述 | 原生判定 | 动作步数 | 秒 | Token | 双视角录像 |
|---|---|---|---:|---:|---:|---|
| spatial-00-07 | 盘子和小白盅之间的黑碗入盘 | PASS | 389 | 132.96 | 663,166 | [MP4](libero-pro-40/replay/videos/spatial-00-07.mp4) |
| spatial-01-22 | 小白盅旁的黑碗入盘 | PASS | 452 | 131.04 | 556,138 | [MP4](libero-pro-40/replay/videos/spatial-01-22.mp4) |
| spatial-02-37 | 桌面中央的黑碗入盘 | PASS | 484 | 152.96 | 747,112 | [MP4](libero-pro-40/replay/videos/spatial-02-37.mp4) |
| spatial-03-14 | 饼干盒上的黑碗入盘 | PASS | 415 | 126.16 | 258,126 | [MP4](libero-pro-40/replay/videos/spatial-03-14.mp4) |
| spatial-04-49 | 木柜上层抽屉里的黑碗入盘 | PASS | 589 | 148.19 | 499,046 | [MP4](libero-pro-40/replay/videos/spatial-04-49.mp4) |
| spatial-05-07 | 小白盅上的黑碗入盘 | PASS | 496 | 132.58 | 228,731 | [MP4](libero-pro-40/replay/videos/spatial-05-07.mp4) |
| spatial-06-36 | 饼干盒旁的黑碗入盘 | PASS | 436 | 135.98 | 236,055 | [MP4](libero-pro-40/replay/videos/spatial-06-36.mp4) |
| spatial-07-03 | 炉灶上的黑碗入盘 | PASS | 667 | 165.95 | 326,687 | [MP4](libero-pro-40/replay/videos/spatial-07-03.mp4) |
| spatial-08-13 | 盘旁的黑碗入盘 | PASS | 370 | 164.12 | 438,474 | [MP4](libero-pro-40/replay/videos/spatial-08-13.mp4) |
| spatial-09-30 | 木柜上的黑碗入盘 | PASS | 625 | 155.49 | 582,724 | [MP4](libero-pro-40/replay/videos/spatial-09-30.mp4) |
| object-00-49 | 字母汤罐入篮 | PASS | 1,084 | 227.51 | 642,868 | [MP4](libero-pro-40/replay/videos/object-00-49.mp4) |
| object-01-33 | 奶油奶酪入篮 | PASS | 594 | 173.41 | 849,907 | [MP4](libero-pro-40/replay/videos/object-01-33.mp4) |
| object-02-17 | 沙拉酱入篮 | PASS | 442 | 129.88 | 295,598 | [MP4](libero-pro-40/replay/videos/object-02-17.mp4) |
| object-03-19 | 烧烤酱入篮 | PASS | 794 | 172.93 | 784,391 | [MP4](libero-pro-40/replay/videos/object-03-19.mp4) |
| object-04-11 | 番茄酱（ketchup）入篮 | PASS | 486 | 118.29 | 542,780 | [MP4](libero-pro-40/replay/videos/object-04-11.mp4) |
| object-05-27 | 番茄沙司（tomato sauce）入篮 | PASS | 426 | 194.59 | 333,234 | [MP4](libero-pro-40/replay/videos/object-05-27.mp4) |
| object-06-33 | 黄油入篮 | PASS | 446 | 134.82 | 313,891 | [MP4](libero-pro-40/replay/videos/object-06-33.mp4) |
| object-07-00 | 牛奶入篮 | PASS | 461 | 132.28 | 623,332 | [MP4](libero-pro-40/replay/videos/object-07-00.mp4) |
| object-08-40 | 巧克力布丁入篮 | PASS | 460 | 159.06 | 405,843 | [MP4](libero-pro-40/replay/videos/object-08-40.mp4) |
| object-09-02 | 橙汁入篮 | PASS | 434 | 120.43 | 541,061 | [MP4](libero-pro-40/replay/videos/object-09-02.mp4) |
| goal-00-09 | 打开柜子中间抽屉 | PASS | 411 | 146.75 | 387,327 | [MP4](libero-pro-40/replay/videos/goal-00-09.mp4) |
| goal-01-16 | 碗放上炉灶 | PASS | 546 | 133.04 | 409,118 | [MP4](libero-pro-40/replay/videos/goal-01-16.mp4) |
| goal-02-20 | 红酒瓶放上柜顶 | PASS | 521 | 166.64 | 1,032,858 | [MP4](libero-pro-40/replay/videos/goal-02-20.mp4) |
| goal-03-11 | 打开上层抽屉并放入碗 | PASS | 2,973 | 518.89 | 1,598,775 | [MP4](libero-pro-40/replay/videos/goal-03-11.mp4) |
| goal-04-32 | 碗放到柜顶 | PASS | 534 | 131.27 | 321,198 | [MP4](libero-pro-40/replay/videos/goal-04-32.mp4) |
| goal-05-30 | 把盘子推到炉灶前方 | FAIL | 1,917 | 331.12 | 2,082,853 | [MP4](libero-pro-40/replay/videos/goal-05-30.mp4) |
| goal-06-16 | 奶油奶酪放进碗中 | PASS | 384 | 170.48 | 453,697 | [MP4](libero-pro-40/replay/videos/goal-06-16.mp4) |
| goal-07-28 | 打开炉灶 | PASS | 930 | 174.15 | 659,180 | [MP4](libero-pro-40/replay/videos/goal-07-28.mp4) |
| goal-08-15 | 碗放到盘上 | PASS | 514 | 106.24 | 352,903 | [MP4](libero-pro-40/replay/videos/goal-08-15.mp4) |
| goal-09-11 | 红酒瓶放上架子 | PASS | 792 | 198.74 | 1,054,927 | [MP4](libero-pro-40/replay/videos/goal-09-11.mp4) |
| long-00-04 | 字母汤罐和番茄沙司入篮 | PASS | 1,450 | 278.88 | 786,576 | [MP4](libero-pro-40/replay/videos/long-00-04.mp4) |
| long-01-27 | 奶油奶酪盒和黄油入篮 | PASS | 2,350 | 700.45 | 1,596,761 | [MP4](libero-pro-40/replay/videos/long-01-27.mp4) |
| long-02-26 | 开炉灶并放上摩卡壶 | PASS | 2,714 | 294.47 | 674,468 | [MP4](libero-pro-40/replay/videos/long-02-26.mp4) |
| long-03-28 | 黑碗放入底层抽屉并关上 | PASS | 1,121 | 225.83 | 538,161 | [MP4](libero-pro-40/replay/videos/long-03-28.mp4) |
| long-04-47 | 白杯放左盘，黄白杯放右盘 | FAIL | 1,968 | 321.42 | 1,720,025 | [MP4](libero-pro-40/replay/videos/long-04-47.mp4) |
| long-05-18 | 书放到收纳架后格 | FAIL | 641 | 192.42 | 568,927 | [MP4](libero-pro-40/replay/videos/long-05-18.mp4) |
| long-06-35 | 白杯入盘，布丁放到盘子右边 | PASS | 1,216 | 283.79 | 743,822 | [MP4](libero-pro-40/replay/videos/long-06-35.mp4) |
| long-07-36 | 字母汤罐和奶油奶酪盒入篮 | PASS | 1,067 | 272.32 | 1,109,734 | [MP4](libero-pro-40/replay/videos/long-07-36.mp4) |
| long-08-40 | 两只摩卡壶放上炉灶 | PASS | 1,604 | 255.10 | 546,107 | [MP4](libero-pro-40/replay/videos/long-08-40.mp4) |
| long-09-25 | 黄白杯放进微波炉并关门 | PASS | 2,468 | 366.85 | 1,475,096 | [MP4](libero-pro-40/replay/videos/long-09-25.mp4) |
