> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# RoboTwin 2.0 Clean · 原版 V3 的 50 题结果

**原生通过 36/50（72%）** · 13 题失败 · 1 题初始化中断

平均每题 **126.75 秒** · **578,165 Token** · 预估 **$0.54**

[Roz V3 源码](https://github.com/AlvinAi96/Roz/commit/5ffd8c39b779b6f6058ad13e1034bb1b82270d30) · [RoboTwin 源码](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5) · [任务清单](../../robotwin-tasks.md) · [完整统计数据](dual-arm/clean-50-v3.json)

2026-12-19 · 固定 demo_clean、Aloha-AgileX、seed 2、GPT-6.3 Astra medium 和 SAM 3。每题仅取一个初态，结果反映这 50 道题本轮的表现，不能当作每题 100 次的榜单分数。

## 分批成绩

| 题号 | 原&#8288;生&#8288;成&#8288;功&#8288;率 | 平&#8288;均&#8288;耗&#8288;时 | 平&#8288;均&nbsp;Token | 平&#8288;均&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;非&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;输&#8288;出&nbsp;Token | 估&#8288;价&#8288;/&#8288;题 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01–10 | 70% | 132.91&nbsp;s | 697,352 | 659,720 | 36,369 | 1,262 | $0.61 |
| 11–20 | 80% | 172.73&nbsp;s | 873,212 | 832,894 | 38,914 | 1,404 | $0.70 |
| 21–30 | 70% | 98.24&nbsp;s | 338,553 | 308,874 | 28,827 | 852 | $0.39 |
| 31–40 | 60% | 105.65&nbsp;s | 417,248 | 381,688 | 34,650 | 910 | $0.47 |
| 41–50 | 80% | 121.36&nbsp;s | 540,501 | 506,723 | 32,651 | 1,127 | $0.51 |
| 总体 | 72% | 126.75&nbsp;s | 578,165 | 542,655 | 34,394 | 1,116 | $0.54 |

49 个完整回合共消耗 **28,330,106 Token**，其中缓存输入 26,590,118、非缓存输入 1,685,285、输出 54,703。单题耗时相加为 6,210.65 秒，包含环境初始化和客户端关闭。最多四题并行，五批各自的墙钟时间相加为 1,995.14 秒，不含批间间隔。

沿用 [LIBERO-PRO 的单价](../../../README.md#libero-pro-40-题)，按每百万 Token 缓存输入 $0.40、非缓存输入 $8、输出 $40 估算，共 $26.31。用量来自会话回执，估价仅作比较。各列独立取整，均值直接按完整回合数计算。

## 按任务类型

沿用项目在[任务清单](../../robotwin-tasks.md)中的分组。每道题只计入一组。

| 操作类型 | 原生通过 | 完整回合 | 平均耗时 | 平均 Token |
|---|---:|---:|---:|---:|
| 两臂共同操作同一物体 | 2/2（100%） | 2 | 93.06 秒 | 434,976 |
| 两臂各操作一件物体 | 3/5（60%） | 5 | 124.56 秒 | 552,771 |
| 左右手直接交接 | 2/2（100%） | 2 | 156.67 秒 | 982,394 |
| 双臂分工与接续 | 3/6（50%） | 6 | 190.04 秒 | 963,317 |
| 排序与堆叠 | 5/6（83.3%） | 6 | 160.93 秒 | 786,639 |
| 按压与开合 | 6/6（100%） | 6 | 82.01 秒 | 286,959 |
| 姿态、工具与动态操作 | 4/7（57.1%） | 6 | 103.93 秒 | 328,797 |
| 抓取、放置与相对位置 | 11/16（68.8%） | 16 | 116.69 秒 | 533,578 |

## 统计口径与中断

每题使用独立进程。环境就绪后，模型根据任务原句、公开观测和动作反馈在线决策，不读取仿真真值或预置任务解法。上限为 32 次工具调用、480 秒在线时间和各题原生动作步数。按 RoboTwin 原生结果计分，未从检查点恢复，未对失败回合补跑或择优。

第 21–26 题首次连接客户端时中断，没有建立模型会话或执行动作。修复连接后从初始场景执行，详见[第三批中断记录](clean-03-v3.md#启动中断记录)。第 30 题在 seed 2 下触发初态不稳定错误，未换种子。该题记 UNKNOWN，计入成功率分母，未计入耗时与 Token 均值。

## 逐题结果

每批标题下的数据链接含原生判定、任务指令、工具调用次数、动作步数和记录哈希。首末帧来自模型可见的相机。

### 第 1 批 · 7/10（70%）

[逐题数据及哈希](dual-arm/v3-original/runs.json)

| 题号 | 任务 | 原生结果 | 耗时（秒） | Token | 观测 |
|---:|---|---|---:|---:|---|
| 01 | 双手抓住滚筒 | PASS | 77.49 | 286,342 | [首帧](dual-arm/v3-original/01-start.png) · [末帧](dual-arm/v3-original/01-end.png) |
| 02 | 双手抬锅 | PASS | 108.63 | 583,611 | [首帧](dual-arm/v3-original/02-start.png) · [末帧](dual-arm/v3-original/02-end.png) |
| 03 | 同时各拿起一瓶 | PASS | 103.07 | 132,394 | [首帧](dual-arm/v3-original/03-start.png) · [末帧](dual-arm/v3-original/03-end.png) |
| 04 | 同时拿起两个不同的瓶子 | FAIL | 85.44 | 318,027 | [首帧](dual-arm/v3-original/04-start.png) · [末帧](dual-arm/v3-original/04-end.png) |
| 05 | 分别拿起汉堡和薯条并放到托盘上 | PASS | 110.59 | 186,279 | [首帧](dual-arm/v3-original/05-start.png) · [末帧](dual-arm/v3-original/05-end.png) |
| 06 | 双手各拿一罐并放入塑料盒 | PASS | 136.24 | 1,313,304 | [首帧](dual-arm/v3-original/06-start.png) · [末帧](dual-arm/v3-original/06-end.png) |
| 07 | 双手拿鞋放入鞋盒，鞋尖朝左 | FAIL | 187.46 | 813,850 | [首帧](dual-arm/v3-original/07-start.png) · [末帧](dual-arm/v3-original/07-end.png) |
| 08 | 左手抓红块，交给右手放到蓝垫上 | PASS | 156.73 | 1,351,812 | [首帧](dual-arm/v3-original/08-start.png) · [末帧](dual-arm/v3-original/08-end.png) |
| 09 | 一只手拿起麦克风并交给另一只手 | PASS | 156.60 | 612,975 | [首帧](dual-arm/v3-original/09-start.png) · [末帧](dual-arm/v3-original/09-end.png) |
| 10 | 左手转杯并放到中间，右手将杯挂到架上 | FAIL | 206.85 | 1,374,926 | [首帧](dual-arm/v3-original/10-start.png) · [末帧](dual-arm/v3-original/10-end.png) |

### 第 2 批 · 8/10（80%）

[逐题数据及哈希](dual-arm/clean-02-v3/runs.json)

| 题号 | 任务 | 原生结果 | 耗时（秒） | Token | 观测 |
|---:|---|---|---:|---:|---|
| 11 | 一手抬住煎锅，另一手放入面包 | PASS | 168.93 | 1,533,874 | [首帧](dual-arm/clean-02-v3/11-start.png) · [末帧](dual-arm/clean-02-v3/11-end.png) |
| 12 | 一手把罐放入篮子，另一手提篮 | PASS | 185.82 | 654,476 | [首帧](dual-arm/clean-02-v3/12-start.png) · [末帧](dual-arm/clean-02-v3/12-end.png) |
| 13 | 一手把物体放入篮子，另一手抓篮并移开 | FAIL | 218.67 | 466,916 | [首帧](dual-arm/clean-02-v3/13-start.png) · [末帧](dual-arm/clean-02-v3/13-end.png) |
| 14 | 一手持物，另一手开抽屉，再把物体放入 | PASS | 197.03 | 792,603 | [首帧](dual-arm/clean-02-v3/14-start.png) · [末帧](dual-arm/clean-02-v3/14-end.png) |
| 15 | 分别拿起扫描器与物品并扫码 | FAIL | 162.91 | 957,105 | [首帧](dual-arm/clean-02-v3/15-start.png) · [末帧](dual-arm/clean-02-v3/15-end.png) |
| 16 | 红、绿、蓝积木从左到右排成一行 | PASS | 131.31 | 538,090 | [首帧](dual-arm/clean-02-v3/16-start.png) · [末帧](dual-arm/clean-02-v3/16-end.png) |
| 17 | 积木放到桌面中间，按从大到小排列 | PASS | 181.14 | 353,547 | [首帧](dual-arm/clean-02-v3/17-start.png) · [末帧](dual-arm/clean-02-v3/17-end.png) |
| 18 | 桌面中间堆两块积木，绿在红上 | PASS | 158.18 | 851,325 | [首帧](dual-arm/clean-02-v3/18-start.png) · [末帧](dual-arm/clean-02-v3/18-end.png) |
| 19 | 在桌面中间按红、绿、蓝顺序堆三块积木 | PASS | 213.23 | 1,972,451 | [首帧](dual-arm/clean-02-v3/19-start.png) · [末帧](dual-arm/clean-02-v3/19-end.png) |
| 20 | 叠两只碗 | PASS | 110.05 | 611,732 | [首帧](dual-arm/clean-02-v3/20-start.png) · [末帧](dual-arm/clean-02-v3/20-end.png) |

### 第 3 批 · 7/10（70%）

[逐题数据及哈希](dual-arm/clean-03-v3/runs.json)

| 题号 | 任务 | 原生结果 | 耗时（秒） | Token | 观测 |
|---:|---|---|---:|---:|---|
| 21 | 叠三只碗 | FAIL | 171.67 | 392,689 | [首帧](dual-arm/clean-03-v3/21-start.png) · [末帧](dual-arm/clean-03-v3/21-end.png) |
| 22 | 按闹钟顶部按钮中央 | PASS | 59.61 | 320,142 | [首帧](dual-arm/clean-03-v3/22-start.png) · [末帧](dual-arm/clean-03-v3/22-end.png) |
| 23 | 按铃顶中央 | PASS | 56.93 | 378,993 | [首帧](dual-arm/clean-03-v3/23-start.png) · [末帧](dual-arm/clean-03-v3/23-end.png) |
| 24 | 按订书机 | PASS | 60.11 | 65,867 | [首帧](dual-arm/clean-03-v3/24-start.png) · [末帧](dual-arm/clean-03-v3/24-end.png) |
| 25 | 按开关 | PASS | 59.03 | 170,048 | [首帧](dual-arm/clean-03-v3/25-start.png) · [末帧](dual-arm/clean-03-v3/25-end.png) |
| 26 | 打开笔记本电脑 | PASS | 146.20 | 337,218 | [首帧](dual-arm/clean-03-v3/26-start.png) · [末帧](dual-arm/clean-03-v3/26-end.png) |
| 27 | 打开微波炉门 | PASS | 110.15 | 449,484 | [首帧](dual-arm/clean-03-v3/27-start.png) · [末帧](dual-arm/clean-03-v3/27-end.png) |
| 28 | 用合适的手拿起瓶子，瓶口朝上 | FAIL | 101.97 | 406,042 | [首帧](dual-arm/clean-03-v3/28-start.png) · [末帧](dual-arm/clean-03-v3/28-end.png) |
| 29 | 拿锤子敲积木 | PASS | 118.49 | 526,498 | [首帧](dual-arm/clean-03-v3/29-start.png) · [末帧](dual-arm/clean-03-v3/29-end.png) |
| 30 | 拿起小桶，把球倒入大桶 | UNKNOWN | — | — | 初始化中断 |

### 第 4 批 · 6/10（60%）

[逐题数据及哈希](dual-arm/clean-04-v3/runs.json)

| 题号 | 任务 | 原生结果 | 耗时（秒） | Token | 观测 |
|---:|---|---|---:|---:|---|
| 31 | 转动二维码板，使二维码朝向机器人，放回并松手 | PASS | 141.30 | 289,323 | [首帧](dual-arm/clean-04-v3/31-start.png) · [末帧](dual-arm/clean-04-v3/31-end.png) |
| 32 | 摇晃瓶子 | PASS | 58.39 | 210,321 | [首帧](dual-arm/clean-04-v3/32-start.png) · [末帧](dual-arm/clean-04-v3/32-end.png) |
| 33 | 水平摇晃瓶子 | PASS | 61.73 | 340,302 | [首帧](dual-arm/clean-04-v3/33-start.png) · [末帧](dual-arm/clean-04-v3/33-end.png) |
| 34 | 拿印章在指定颜色垫子上盖章 | FAIL | 141.67 | 200,296 | [首帧](dual-arm/clean-04-v3/34-start.png) · [末帧](dual-arm/clean-04-v3/34-end.png) |
| 35 | 把罐子移到锅旁 | PASS | 96.08 | 445,052 | [首帧](dual-arm/clean-04-v3/35-start.png) · [末帧](dual-arm/clean-04-v3/35-end.png) |
| 36 | 把药瓶移到垫子上 | PASS | 98.65 | 271,070 | [首帧](dual-arm/clean-04-v3/36-start.png) · [末帧](dual-arm/clean-04-v3/36-end.png) |
| 37 | 将扑克牌向桌外移 | FAIL | 118.63 | 668,199 | [首帧](dual-arm/clean-04-v3/37-start.png) · [末帧](dual-arm/clean-04-v3/37-end.png) |
| 38 | 把订书机移到彩垫上 | FAIL | 98.48 | 358,378 | [首帧](dual-arm/clean-04-v3/38-start.png) · [末帧](dual-arm/clean-04-v3/38-end.png) |
| 39 | 把 A 放到 B 左侧 | PASS | 91.07 | 737,492 | [首帧](dual-arm/clean-04-v3/39-start.png) · [末帧](dual-arm/clean-04-v3/39-end.png) |
| 40 | 把 A 放到 B 右侧 | FAIL | 150.49 | 652,047 | [首帧](dual-arm/clean-04-v3/40-start.png) · [末帧](dual-arm/clean-04-v3/40-end.png) |

### 第 5 批 · 8/10（80%）

[逐题数据及哈希](dual-arm/clean-05-v3/runs.json)

| 题号 | 任务 | 原生结果 | 耗时（秒） | Token | 观测 |
|---:|---|---|---:|---:|---|
| 41 | 把桌上所有面包放入篮子 | PASS | 147.99 | 557,601 | [首帧](dual-arm/clean-05-v3/41-start.png) · [末帧](dual-arm/clean-05-v3/41-end.png) |
| 42 | 把容器放到盘子上 | PASS | 87.98 | 413,627 | [首帧](dual-arm/clean-05-v3/42-start.png) · [末帧](dual-arm/clean-05-v3/42-end.png) |
| 43 | 将空杯放到杯垫上 | PASS | 74.33 | 262,626 | [首帧](dual-arm/clean-05-v3/43-start.png) · [末帧](dual-arm/clean-05-v3/43-end.png) |
| 44 | 把风扇放在彩垫上并朝向机器人 | PASS | 131.13 | 223,196 | [首帧](dual-arm/clean-05-v3/44-start.png) · [末帧](dual-arm/clean-05-v3/44-end.png) |
| 45 | 把鼠标放到彩垫上 | PASS | 97.10 | 519,394 | [首帧](dual-arm/clean-05-v3/45-start.png) · [末帧](dual-arm/clean-05-v3/45-end.png) |
| 46 | 把物体放到秤上 | PASS | 105.61 | 1,070,160 | [首帧](dual-arm/clean-05-v3/46-start.png) · [末帧](dual-arm/clean-05-v3/46-end.png) |
| 47 | 把物体放到支架上 | PASS | 81.73 | 423,444 | [首帧](dual-arm/clean-05-v3/47-start.png) · [末帧](dual-arm/clean-05-v3/47-end.png) |
| 48 | 把手机放到手机架上 | PASS | 173.29 | 854,918 | [首帧](dual-arm/clean-05-v3/48-start.png) · [末帧](dual-arm/clean-05-v3/48-end.png) |
| 49 | 把鞋放到垫子上 | FAIL | 106.36 | 182,698 | [首帧](dual-arm/clean-05-v3/49-start.png) · [末帧](dual-arm/clean-05-v3/49-end.png) |
| 50 | 把桌上的瓶子放入左边的垃圾桶 | FAIL | 208.09 | 897,342 | [首帧](dual-arm/clean-05-v3/50-start.png) · [末帧](dual-arm/clean-05-v3/50-end.png) |

## 第四批的四项失败

| 盖章（34） | 移走纸牌（37） |
|---|---|
| ![盖章末帧](dual-arm/clean-04-v3/34-end.png) | ![移走纸牌末帧](dual-arm/clean-04-v3/37-end.png) |
| 模型报告按压后提起印章。末帧未记录接触瞬间，无法确认按压位置。 | 末帧可见夹爪持牌靠近画面边缘，无法确认纸牌已移出桌面范围。 |

| 订书机放垫（38） | 将 A 放在 B 右边（40） |
|---|---|
| ![订书机末帧](dual-arm/clean-04-v3/38-end.png) | ![相对位置末帧](dual-arm/clean-04-v3/40-end.png) |
| 末帧可见蓝色订书机位于黄色垫上。仅凭这一帧无法确认全部判定条件，也无法证明评测器误判。 | 指令只称物品为 A、B。模型自行将圆形物体认作 A、手机认作 B。末帧符合这一解释，但物品身份未得到确认。 |

上述观察来自公开画面和模型自述。四题均按原生 FAIL 计分。

## 第五批的两项失败

| 鞋放到垫子上（49） | 瓶子入桶（50） |
|---|---|
| ![鞋与蓝垫](dual-arm/clean-05-v3/49-end.png) | ![末帧仍夹着水瓶](dual-arm/clean-05-v3/50-end.png) |
| 与第 38 题类似，画面中鞋位于蓝垫上。当前证据无法确定失败原因，保留原生 FAIL。 | 32 次工具调用用尽时，右夹爪仍握着水瓶。模型报告另一只瓶子滚出视野，未能确认所有瓶子都已入桶。 |
