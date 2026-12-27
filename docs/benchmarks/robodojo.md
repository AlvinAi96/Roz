# RoboDojo

[实验总览](README.md) · [环境与运行](../../scripts/robodojo/README.md) · [基准实现](../../src/roz/benchmarks/robodojo/README.md)

**通过 27/34（79.4%）**。耗时中位数 506.9 秒，平均每回合 2,279,298 Token，估价 1.518 美元。

## 基准介绍

桌面双臂机器人需要完成折衣、拧螺母、整理桌面、记住并复现顺序等任务。

[项目](https://github.com/RoboDojo-Benchmark/RoboDojo) · [论文](https://arxiv.org/html/2607.04434v1) · [评测规则](https://robodojo-benchmark.com/leaderboard/protocol)

| 项目 | 说明 |
|---|---|
| 硬件平台 | ARX X5 双臂，关节控制 |
| 仿真环境 | Isaac Sim 6.0.0.1，使用[兼容补丁](../../scripts/robodojo/README.md) |
| 可用观测 | 头部和左右腕部 RGB 图像、标定与关节反馈。空间位置由多视角像素三角测量得到 |
| 任务规模 | 官方仿真共 42 题。泛化 12、精细操作 8、长程 8、记忆 6、开放任务 8 |

## 评测方法

**官方评测**　[Agent Track](https://robodojo-benchmark.com/leaderboard/agent-rule)只计前四类，按类等权。只要求一个评测种子，仍要覆盖公开布局并由官方用隐藏布局复核。[原论文第 5 节](https://arxiv.org/html/2607.04434v1)另含开放任务，五类等权，每题测 50 次，泛化类含常规和随机场景各 25 次。

**Roz 评测**　覆盖 Agent Track 全部 34 题（12 + 8 + 8 + 6），每题只测一个固定布局，执行一次。8 道开放任务不计入该赛道。

- **初态**　所有回合固定种子 0、布局 0。`align_blocks` 只做自检。
- **上限**　外层请求和内部操作各 250 次，每段最多 20 个控制步，模型会话 1,800 秒。
- **判分**　取上游 `success` 判断成败，部分进度 `score` 单列。主指标按 34 题等权，另报四类等权均值。见[核验入口](../../scripts/robodojo/run.py)。

**仅供工程参考。** [规则第 3 节](https://robodojo-benchmark.com/leaderboard/agent-rule)禁止根据本地或官方布局的试跑反馈迭代参赛方案。开发时用过折衣、烤面包和装箱的回放来改进通用夹爪与路径控制。正式测试前已固定执行代码，但开发过程不符合参榜限制，也未做隐藏布局核验。

[任务清单](../../configs/robodojo/tasks.json) · [预算与初态](../../configs/robodojo/run.json) · [允许的工具](../../configs/robodojo/tools.json)

## 结果汇总

| 任务类型 | 任务指令（本组首题） | 首题视频 | 成功 | 人工复核 |
| --- | --- | --- | --- | --- |
| 泛化 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 9/12（75.0%） | 待复核 12 例 |
| 精细操作 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) | `013` | 6/8（75.0%） | 待复核 8 例 |
| 长程 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) | `021` | 6/8（75.0%） | 待复核 8 例 |
| 记忆 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 6/6（100.0%） | 待复核 6 例 |

按题平均得分 82.94 / 100。按四个维度等权，成功率 81.25%，平均分 84.64 / 100。

**同题对照**　与[最早全量](README.md#与最早全量记录对照)的 34 个相同初态相比，通过数 30 → 27，平均运行时间 -15.0%，平均 Token -27.6%。运行时间按两版都有的内部计时统计。两版都通过的 27 题中，21 题同时更快、更省 Token。

旧版提示提供桌面高度。本次由图像测量，控制方式也有变化，不能把差异归因于单个改动。

## 逐题结果

视频编号对应私有复核包内的同名基准和三位编号。中文指令为简写。英文原文、题名和种子见下方明细。得分为百分制。

| 类型 | 布局 | 任务指令 | 视频 | 判定 | 得分 | 人工复核 |
| --- | --- | --- | --- | --- | --- | --- |
| 泛化 | 0 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) | `002` | 失败 | 0.00 | 待复核 |
| 泛化 | 0 | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) | `003` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) | `004` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) | `005` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) | `006` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) | `007` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) | `008` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) | `009` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) | `010` | 失败 | 15.00 | 待复核 |
| 泛化 | 0 | [先挂好耳机，再把合上的电脑竖放入架](../../configs/robodojo/tasks.json#L88) | `011` | 失败 | 20.00 | 待复核 |
| 泛化 | 0 | [用刷子把目标物扫进簸箕](../../configs/robodojo/tasks.json#L96) | `012` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) | `013` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [取出硬币并投入储钱罐](../../configs/robodojo/tasks.json#L112) | `014` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [按颜色配对并拧紧螺母](../../configs/robodojo/tasks.json#L120) | `015` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [把钥匙插到底后顺时针旋转](../../configs/robodojo/tasks.json#L128) | `016` | 失败 | 15.00 | 待复核 |
| 精细操作 | 0 | [把所有试管逐根竖直插入架内](../../configs/robodojo/tasks.json#L136) | `017` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [从左到右逐键敲击木琴](../../configs/robodojo/tasks.json#L144) | `018` | 失败 | 0.00 | 待复核 |
| 精细操作 | 0 | [将充电器完全插入指定插孔](../../configs/robodojo/tasks.json#L152) | `019` | 通过 | 100.00 | 待复核 |
| 精细操作 | 0 | [将杯中所有小球倒入花瓶](../../configs/robodojo/tasks.json#L160) | `020` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) | `021` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [把所有鸡蛋放入蛋盒并合盖](../../configs/robodojo/tasks.json#L176) | `022` | 失败 | 10.00 | 待复核 |
| 长程 | 0 | [把所有笔按要求放进笔筒](../../configs/robodojo/tasks.json#L184) | `023` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [看对方出牌，翻开匹配的三张牌杠牌](../../configs/robodojo/tasks.json#L192) | `024` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [将闹钟、摆件、鼠标和键盘放到指定位置](../../configs/robodojo/tasks.json#L200) | `025` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) | `026` | 失败 | 60.00 | 待复核 |
| 长程 | 0 | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) | `027` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) | `028` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) | `030` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) | `031` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) | `032` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) | `033` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) | `034` | 通过 | 100.00 | 待复核 |

<details><summary>查看任务名、初态和指令原文</summary>

点击各行指令查看原文。

| 视频 | 任务名 | 种子 | 任务指令 |
| --- | --- | --- | --- |
| `001` | `arrange_largest_number` | 0 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) |
| `002` | `fold_clothes` | 0 | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) |
| `003` | `hang_mugs` | 0 | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) |
| `004` | `make_toast` | 0 | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) |
| `005` | `pack_objects_into_box` | 0 | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) |
| `006` | `pour_liquid_into_cup` | 0 | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) |
| `007` | `push_T` | 0 | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) |
| `008` | `sort_nesting_dolls_by_size` | 0 | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) |
| `009` | `stack_blocks` | 0 | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) |
| `010` | `stack_bowls` | 0 | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) |
| `011` | `store_laptop_and_headphones` | 0 | [先挂好耳机，再把合上的电脑竖放入架](../../configs/robodojo/tasks.json#L88) |
| `012` | `sweep_blocks` | 0 | [用刷子把目标物扫进簸箕](../../configs/robodojo/tasks.json#L96) |
| `013` | `build_tower` | 0 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) |
| `014` | `deposit_coin` | 0 | [取出硬币并投入储钱罐](../../configs/robodojo/tasks.json#L112) |
| `015` | `fasten_screws` | 0 | [按颜色配对并拧紧螺母](../../configs/robodojo/tasks.json#L120) |
| `016` | `insert_key` | 0 | [把钥匙插到底后顺时针旋转](../../configs/robodojo/tasks.json#L128) |
| `017` | `insert_tubes` | 0 | [把所有试管逐根竖直插入架内](../../configs/robodojo/tasks.json#L136) |
| `018` | `play_Xylophone` | 0 | [从左到右逐键敲击木琴](../../configs/robodojo/tasks.json#L144) |
| `019` | `plug_in_charger` | 0 | [将充电器完全插入指定插孔](../../configs/robodojo/tasks.json#L152) |
| `020` | `pour_balls_into_vase` | 0 | [将杯中所有小球倒入花瓶](../../configs/robodojo/tasks.json#L160) |
| `021` | `classify_objects` | 0 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) |
| `022` | `fill_egg_holder` | 0 | [把所有鸡蛋放入蛋盒并合盖](../../configs/robodojo/tasks.json#L176) |
| `023` | `fill_pen_holder` | 0 | [把所有笔按要求放进笔筒](../../configs/robodojo/tasks.json#L184) |
| `024` | `make_kong` | 0 | [看对方出牌，翻开匹配的三张牌杠牌](../../configs/robodojo/tasks.json#L192) |
| `025` | `organize_table` | 0 | [将闹钟、摆件、鼠标和键盘放到指定位置](../../configs/robodojo/tasks.json#L200) |
| `026` | `play_stacking_toy` | 0 | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) |
| `027` | `play_tic_tac_toe` | 0 | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) |
| `028` | `put_bottles_into_dustbin` | 0 | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) |
| `029` | `cover_blocks` | 0 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) |
| `030` | `imitate_sorting_sequence` | 0 | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) |
| `031` | `match_and_pick_from_conveyor` | 0 | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) |
| `032` | `press_by_number` | 0 | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) |
| `033` | `swap_T` | 0 | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) |
| `034` | `swap_blocks` | 0 | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) |

</details>

<details><summary>查看每题耗时、Token 和估价</summary>

时间含启动和模型等待。费用按请求用量估算。

| 视频 | 秒 | Token | 模型请求 | 回传图像 | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| `001` | 512.4 | 2,314,557 | 59 | 135 | 1.610 |
| `002` | 554.1 | 1,997,948 | 58 | 114 | 1.425 |
| `003` | 530.6 | 2,131,428 | 62 | 111 | 1.513 |
| `004` | 574.1 | 2,041,750 | 55 | 123 | 1.462 |
| `005` | 1,036.1 | 6,579,533 | 108 | 225 | 3.779 |
| `006` | 441.8 | 597,045 | 30 | 51 | 0.540 |
| `007` | 554.0 | 2,854,641 | 68 | 138 | 1.914 |
| `008` | 601.6 | 2,338,806 | 61 | 126 | 1.635 |
| `009` | 248.8 | 378,198 | 21 | 39 | 0.405 |
| `010` | 925.2 | 6,343,178 | 114 | 192 | 3.529 |
| `011` | 882.1 | 7,739,715 | 131 | 198 | 4.208 |
| `012` | 448.2 | 1,695,558 | 54 | 99 | 1.245 |
| `013` | 535.5 | 1,965,613 | 54 | 108 | 1.441 |
| `014` | 466.7 | 2,034,276 | 59 | 96 | 1.376 |
| `015` | 921.4 | 3,047,385 | 70 | 135 | 1.997 |
| `016` | 374.0 | 1,294,965 | 45 | 81 | 0.978 |
| `017` | 444.3 | 1,708,232 | 52 | 99 | 1.216 |
| `018` | 382.6 | 1,627,579 | 55 | 87 | 1.169 |
| `019` | 353.4 | 1,231,224 | 44 | 72 | 0.965 |
| `020` | 496.3 | 2,250,131 | 64 | 114 | 1.557 |
| `021` | 467.8 | 1,192,018 | 42 | 78 | 0.968 |
| `022` | 1,010.4 | 2,286,663 | 59 | 132 | 1.604 |
| `023` | 874.7 | 5,324,864 | 106 | 183 | 3.003 |
| `024` | 501.4 | 1,961,672 | 55 | 111 | 1.395 |
| `025` | 1,000.4 | 2,812,224 | 69 | 138 | 1.879 |
| `026` | 1,082.0 | 2,561,918 | 63 | 129 | 1.756 |
| `027` | 1,204.0 | 1,641,982 | 52 | 93 | 1.141 |
| `028` | 466.3 | 1,828,978 | 54 | 108 | 1.309 |
| `029` | 343.0 | 679,726 | 31 | 57 | 0.618 |
| `030` | 816.1 | 2,382,973 | 64 | 120 | 1.581 |
| `031` | 316.0 | 472,648 | 24 | 42 | 0.461 |
| `032` | 293.4 | 628,604 | 29 | 60 | 0.598 |
| `033` | 300.9 | 656,111 | 29 | 54 | 0.602 |
| `034` | 383.1 | 894,000 | 34 | 72 | 0.739 |

</details>

<details><summary>查看规划拒绝与重复图片</summary>

规划或路径拒绝 170 次。其中 85 次直接调用没有执行动作，三路图像与相邻回包完全相同，省去 255 张重复图片。当前数值和拒绝原因照常发送。 执行状态按控制段统计，重复查看同一帧只计一次。部分执行表示只走了原计划的一段。图片减少量按回执核对，不能直接换算为节省的 Token。

复核 15,048 对同一运动段内相邻的关节指令。其中 4,377 对单轴变化超过 0.05 弧度，均满足移动手全开指令与两指实测行程各达 90% 的条件。检查不含每段第一步，不能据此推算节约的时间。 路径拒绝 41 次，到位超差 43 次，小步受阻 0 次。这些是控制器回执，不能直接说明对任务成功率的影响。

| 视频 | 内部操作 | 零步拒绝 | 部分执行 | 省去图片 |
| --- | --- | --- | --- | --- |
| `001` | 75 | 1 | 7 | 0 |
| `002` | 56 | 5 | 6 | 6 |
| `003` | 64 | 5 | 2 | 3 |
| `004` | 64 | 4 | 4 | 6 |
| `005` | 135 | 10 | 15 | 0 |
| `006` | 25 | 1 | 2 | 3 |
| `007` | 122 | 0 | 2 | 0 |
| `008` | 102 | 5 | 3 | 3 |
| `009` | 31 | 0 | 2 | 0 |
| `010` | 115 | 16 | 5 | 27 |
| `011` | 118 | 28 | 12 | 60 |
| `012` | 70 | 6 | 3 | 3 |
| `013` | 109 | 3 | 4 | 0 |
| `014` | 55 | 20 | 4 | 42 |
| `015` | 177 | 1 | 3 | 0 |
| `016` | 42 | 10 | 9 | 24 |
| `017` | 55 | 0 | 9 | 0 |
| `018` | 56 | 3 | 3 | 0 |
| `019` | 35 | 0 | 8 | 0 |
| `020` | 75 | 13 | 2 | 27 |
| `021` | 78 | 2 | 3 | 0 |
| `022` | 77 | 0 | 10 | 0 |
| `023` | 94 | 12 | 15 | 24 |
| `024` | 59 | 7 | 8 | 18 |
| `025` | 122 | 4 | 4 | 0 |
| `026` | 129 | 0 | 2 | 0 |
| `027` | 85 | 2 | 11 | 0 |
| `028` | 69 | 7 | 7 | 6 |
| `029` | 60 | 1 | 3 | 0 |
| `030` | 119 | 2 | 5 | 0 |
| `031` | 35 | 0 | 2 | 0 |
| `032` | 58 | 0 | 3 | 0 |
| `033` | 43 | 1 | 3 | 3 |
| `034` | 53 | 1 | 3 | 0 |

</details>

<details><summary>装箱后怎样归位</summary>

看视频 `005` 末尾。第 84 次请求让手臂回到本回合首帧姿态。受单段 20 步限制，左臂先走 20 步，再走 9 步。末帧左臂离首帧位置约 0.76 毫米，右臂约 0.03 毫米。显式归位时[规划器](../../src/roz/benchmarks/robodojo/joint/motion.py)可直接使用首帧实测关节角，减少同一末端姿态对应多组关节解的歧义。

</details>

视频 `026` 对应的会话记录到 1 次模型服务断流重试。相邻用量回执最长间隔 322.5 秒，不能全部归为网络耗时。原会话恢复后正常结束，等待未扣除，未另开回合。Token 和费用只统计收到的回执。

## 失败分析

与[最早全量记录](README.md#与最早全量记录对照)按题目和种子对照。下列数字为本次视频编号。

- 上次通过、本次失败的回合有 `010`、`016`、`026`。
- 两次都失败的回合有 `002`、`011`、`018`、`022`。

| 视频 | 初步分类 | 观察结果 | 人工复核 |
| --- | --- | --- | --- |
| `002` | 执行未完成 | 松爪后两袖重新展开 | 待复核 |
| `010` | 执行未完成 | 叠碗后未能在步数内归位 | 待复核 |
| `011` | 语义待定 | 耳机已挂上，电脑入架深度和角度未通过 | 待复核 |
| `016` | 执行未完成 | 改为放回桌面再换手，未留足插入和旋转的时间 | 待复核 |
| `018` | 语义待定 | 完成了八次下探，独立回放中第一击速度不足 | 待复核 |
| `022` | 执行未完成 | 篮里仍有一枚鸡蛋，盒盖未合 | 待复核 |
| `026` | 判据差异 | 四组积木都已套上，独立回放中两块方片未通过 1 毫米对齐检查 | 待复核 |

展开编号可查指令原文、失败依据和录像时间。分类只供复核，不改分。

<details><summary>002 · 内折两袖，再把衣摆折向肩线</summary>

> First fold both sleeves inward across the torso so that each cuff rests near the opposite underarm, keeping the fabric flat and untwisted. Confirm that the sleeves remain tucked in after release, then fold the lower half of the garment upward toward the shoulders, aligning the hem with the shoulder line and keeping both sleeves inside. Check and correct any incomplete, loose, or misaligned folds. Release the garment, fully open both grippers and return both arms to their initial poses. fold_clothes_random uses the same description.

夹爪把袖口带到衣身上方，松开后两袖滑向外侧。末帧衣身歪斜，下摆没有对齐肩线。已用 499/500 步，双臂归位后未再整理。

**复核重点**　松爪后两袖向外滑。看衣袖和肩线能否保持对齐。

录像　过程 00:04.480 · 过程 00:08.960 · 终局 00:11.960

</details>

<details><summary>010 · 将碗正放并逐个套叠</summary>

> Nest all bowls together into one complete, upright, stable stack. Each bowl must fit properly into the bowl below it rather than merely balancing on a rim, hanging at an angle, or remaining upside down outside the stack. Check for stuck, misaligned, or omitted bowls and adjust the existing stack as needed until every bowl is included. Confirm that the complete stack remains stable after release. Fully open both grippers and return both arms to their initial poses. stack_bowls_random uses the nesting instructions above. For stack_bowls, the bottom bowl must sit flat on the tabletop.

三只碗已叠在一起。末次归位计划要 32 步，剩余 10 步，耗尽 800 步时左手仍高于初始目标 36 厘米。此前 7 段路径因偏离或下探被拒。离线重放的末端轨迹和得分一致，画面有差异。回放中叠放通过，归位未通过。

**复核重点**　叠碗后还要求双臂归位。比较初态与终局的左手高度。

录像　初态 00:00.000 · 过程 00:21.440 · 终局 00:24.480

</details>

<details><summary>011 · 先挂好耳机，再把合上的电脑竖放入架</summary>

> First hang the headphones on their stand with the headband bridge resting securely on the supporting cradle, then close the laptop and place it upright in the vertical laptop rack. Confirm that the stand actually supports the headphones rather than the headphones merely leaning against it, and that the closed laptop's bottom is fully seated inside its rack. Check whether placing either object has disturbed the other, and correct any tilting or displacement. Ensure that both objects remain stably placed after release, with the headphones securely supported and the laptop standing firmly in its rack, without slipping, rocking, or tipping. Release both objects, fully open both grippers and return both arms to their initial poses. store_laptop_and_headphones_random uses the same description.

耳机已经挂上，模型认为电脑也已放好。原生得分只有 20/100。按 687 步原动作独立回放，耳机、合盖和归位通过，电脑直立角度和底部进入支架两项未通过。回放与原记录的末端轨迹和得分一致，图像有差异。

**复核重点**　从腕部视角核对电脑底部是否完全入架、松手后能否直立。

录像　过程 00:11.240 · 过程 00:15.720 · 终局 00:17.960

</details>

<details><summary>016 · 把钥匙插到底后顺时针旋转</summary>

> Insert the key into the lock and turn it clockwise after confirming that it is fully seated. Turn the key to an orientation approximately 60 degrees clockwise from the keyhole's reference orientation when viewed from above. Keep the key properly oriented and inside the keyhole throughout insertion and turning, avoiding slipping out, tilting, or turning only above the opening. Correct any misalignment before continuing. Finish with the key fully inserted and remaining in its turned position. Do not withdraw it. Returning both arms to their initial poses is not required.

旧版右爪在第 151 步夹住钥匙，左手随后松开。本轮左爪先张开把钥匙放回桌面，右爪第 256 步才重新夹住，仅剩 44 步。最后一段计划走 17 步，执行 15 步就达到 300 步上限，未完成插入和旋转。

**复核重点**　换手时先把钥匙放回桌面，结束前未完成插入和转动。

录像　过程 00:03.480 · 过程 00:06.080 · 终局 00:06.960

</details>

<details><summary>018 · 从左到右逐键敲击木琴</summary>

> Use the mallet to strike every xylophone key in sequence from left to right. Between consecutive strikes, raise the mallet by more than 2.5 cm relative to its height at the preceding strike. The mallet head must actually contact the intended key for each strike and leave that key before the next strike, avoiding dragging across keys, missing keys, or merging adjacent strikes. Check the mallet head's actual state and correct any displacement so that every strike in the complete sequence is distinct. Finish after striking all keys. Returning both arms to their initial poses is not required.

第 214 步结束，原生得分为 0。两次独立回放都没通过第一击。细查第 86 步，槌头首次碰到首键时的向下速度为 0.253 米/秒，判据要求超过 0.30 米/秒。回放位姿与原记录一致，渲染像素有差异。速度仅为回放诊断。

**复核重点**　放慢查看每次接触和抬槌。指令写明抬高距离，没写撞击速度。

录像　过程 00:03.560 · 过程 00:04.720 · 终局 00:09.480

</details>

<details><summary>022 · 把所有鸡蛋放入蛋盒并合盖</summary>

> Transfer every egg from the basket into the egg holder, ensuring that each egg is fully inside and resting stably before closing the lid. Keep the holder open until loading is complete. If the lid closes early or an egg is displaced or pushed out, restore the holder and eggs before continuing. Confirm that all eggs are inside and that the lid is completely closed without being propped open by an egg. Fully open both grippers and return both arms to their initial poses.

中途一枚蛋掉到桌面，双手花了多次动作才把它移入盒中。末帧可见盒中三枚、篮里一枚，盖子仍开着。第 695 步模型结束，剩余 5 步。

**复核重点**　核对篮中最后一枚蛋和盒盖是否处理完。

录像　过程 00:09.360 · 过程 00:16.400 · 终局 00:18.720

</details>

<details><summary>026 · 按件数和杆长分组套入积木</summary>

> Assign each group of stacking-toy pieces to the appropriate peg according to the number of pieces in the group and the peg's length. Place each group on its corresponding peg so that the group size matches the length of the peg. Every piece must fit fully onto the peg and settle into place rather than leaning against its side, resting on its top, or remaining suspended above it. Check that each peg holds the correct number of fully seated pieces, including any pieces that are obscured or omitted. Once assembly is complete, fully open both grippers and return both arms to their initial poses.

腕部画面能看到四根柱头，双手已经张开并归位。按记录的 898 个控制步独立回放，10 片均通过插入深度检查，仅两块方片中心的水平间距未小于 1 毫米。原指令没有规定这个公差。两次均为 60 分，机械臂轨迹一致，画面有细微差异。原回合没有保存分项判定，需看录像复核。

**复核重点**　从腕部和正面检查两块黄色方片有无悬空、倾斜。指令未规定水平公差。

录像　过程 00:15.600 · 过程 00:27.280 · 终局 00:31.200

</details>

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

34 题全覆盖只说明题目齐全。每题一个布局无法衡量换布局后还能否完成。

<details>
<summary>按 Agent Track 的四类任务对照</summary>

旧版和本轮均用 Astra medium，同题同初态，信息权限和控制器有变化。右侧三列为[官方四类成功率](https://robodojo-benchmark.com/leaderboard)，依次是 PyRUA-Lean ※、Riemann-RUA 和 HERON-WorldRUA。官方泛化类包含随机场景。

另用 [PyRUA-Lean 复测明细](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/main/integrations/xpolicylab/evaluation/robodojo_summary_official.md)核对这 34 个题名。泛化只取常规场景，其余沿用原表，对 34 题等权重算为 47.35%、53.19 分。这个数只展示采样和权重的影响，不能代替榜单值。

| 分组 | 旧版 | 本轮 | Lean ※ | Riemann | HERON |
| --- | ---: | ---: | ---: | ---: | ---: |
| 泛化 | 10/12 | 9/12（75.0%） | 43.17% | 40.67% | 73.50% |
| 精细操作 | 7/8 | 6/8（75.0%） | 38.25% | 67.50% | 79.25% |
| 长程 | 7/8 | 6/8（75.0%） | 43.75% | 44.50% | 80.50% |
| 记忆 | 6/6 | 6/6（100.0%） | 68.33% | 64.67% | 98.00% |

</details>

**仿真 Agent 赛道**　[官方榜单](https://robodojo-benchmark.com/leaderboard)的 [2026-12-21 数据](https://robodojo-benchmark.com/data/leaderboard.generated.json)。泛化、精细操作、长程、记忆四类等权。阅读时看上文的四类等权结果。Roz 每题只跑一个布局，无法代表跨布局表现。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| GPT-6-Astra | 20.36% | 27.63 |
| PyRUA-Lean ※ | 48.37% | 53.94 |
| Riemann-RUA | 54.34% | 62.16 |
| RPent-HarnessVLA ※ | 71.81% | 76.85 |
| PyRUA-REAL ※ | 76.75% | 81.42 |
| HERON-WorldRUA | 82.81% | 85.87 |
| HyperBrain-RSI ※ | 86.13% | 89.70 |

※ 榜单标记了与[现行规则](https://robodojo-benchmark.com/leaderboard/agent-rule)有差异的提交。具体限制因方法而异。这里按仿真赛道原值列示，未按观测或先验权限做排名。

**五类等权，含开放任务**　[原论文表 1](https://arxiv.org/html/2607.04434v1)覆盖 42 题。保留论文发表时的数字，列顺序统一为成功率、得分。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| OpenVLA-OFT | 0.02% | 0.21 |
| π₀.₅ | 6.91% | 11.41 |
| Hy-Embodied-0.5-VLA | 8.80% | 13.07 |

[PyRUA-Lean 项目中的官方复测](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/main/integrations/xpolicylab/evaluation/robodojo_summary_official.md)用种子 3 测了 42 题。计入开放任务后为 50.35%、55.26 分。上表 Agent 赛道只取四类，因此同一方法显示为 48.37%、53.94 分。

## 复现

按[环境准备](../../scripts/robodojo/README.md)固定资产与依赖，完成 `prepare`。先检查第 1 题，再按[清单](../../configs/robodojo/tasks.json)执行至第 34 题。同一工作目录顺序执行。

```bash
export ROZ_POLICY_MODE=hybrid
"$PY" -B "$RUN" smoke
"$PY" -B "$RUN" run --task 1
"$PY" -B "$RUN" summary
```
