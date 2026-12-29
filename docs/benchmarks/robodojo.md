# RoboDojo

[实验总览](README.md) · [环境与运行](../../scripts/robodojo/README.md) · [基准实现](../../src/roz/benchmarks/robodojo/README.md)

**通过 28/34（82.4%）**。平均每回合 571.8 秒、2,353,486 Token，估价 1.561 美元。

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

**仅供工程参考。** [规则第 3 节](https://robodojo-benchmark.com/leaderboard/agent-rule)禁止根据本地或官方布局的试跑反馈迭代参赛方案。开发阶段曾复查本地试跑和检查点，并在部分相同布局上验证通用夹爪与路径规划的改动。正式测试前已固定执行代码，但开发过程不符合参榜限制，也未做隐藏布局核验。

[任务清单](../../configs/robodojo/tasks.json) · [预算与初态](../../configs/robodojo/run.json) · [允许的工具](../../configs/robodojo/tools.json)

## 结果汇总

| 任务类型 | 本组首题指令 | 首题视频 | 通过 | 人工复核 |
| --- | --- | --- | --- | --- |
| 泛化 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 9/12（75.0%） | 待复核 12 例 |
| 精细操作 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) | `013` | 6/8（75.0%） | 待复核 8 例 |
| 长程 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) | `021` | 7/8（87.5%） | 待复核 8 例 |
| 记忆 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 6/6（100.0%） | 待复核 6 例 |

按题等权，平均得分 85.15 / 100。按四类等权，成功率 **84.38%**，平均得分 **86.61 / 100**。分组题数不同，所以按题、按类会得到不同结果。

## 逐题结果

视频与私有复核包用相同的三位编号，公开仓库不含录像。中文指令为简写，原文见表后。人工复核单独记录，不改变原生判分。全部使用种子 0，得分为百分制。

| 类型 | 布局 | 任务指令 | 视频 | 判定 | 得分 | 人工复核 |
| --- | --- | --- | --- | --- | --- | --- |
| 泛化 | 0 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) | `002` | 失败 | 0.00 | 待复核 |
| 泛化 | 0 | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) | `003` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) | `004` | 失败 | 50.00 | 待复核 |
| 泛化 | 0 | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) | `005` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) | `006` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) | `007` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) | `008` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) | `009` | 通过 | 100.00 | 待复核 |
| 泛化 | 0 | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) | `010` | 通过 | 100.00 | 待复核 |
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
| 长程 | 0 | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) | `026` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) | `027` | 通过 | 100.00 | 待复核 |
| 长程 | 0 | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) | `028` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) | `030` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) | `031` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) | `032` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) | `033` | 通过 | 100.00 | 待复核 |
| 记忆 | 0 | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) | `034` | 通过 | 100.00 | 待复核 |

<details>
<summary>任务名、实际初态和指令原文</summary>

指令较长，点击简写可查原文。

| 视频 | 任务名 | 布局 | 指令 |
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

<details>
<summary>逐题耗时、Token 和估价</summary>

耗时含启动和等待模型回复。推理请求按模型服务回执统计，与工具调用分开计数。美元金额按用量估算。

| 视频 | 秒 | Token | 推理请求 | 图像 | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| `001` | 462.4 | 1,263,801 | 44 | 87 | 1.037 |
| `002` | 495.8 | 1,605,658 | 53 | 96 | 1.164 |
| `003` | 777.1 | 4,848,044 | 101 | 153 | 2.868 |
| `004` | 655.1 | 2,165,284 | 62 | 117 | 1.553 |
| `005` | 1,081.1 | 7,180,884 | 116 | 228 | 4.091 |
| `006` | 512.4 | 815,759 | 34 | 69 | 0.686 |
| `007` | 455.3 | 1,872,349 | 57 | 93 | 1.319 |
| `008` | 1,079.6 | 8,381,301 | 126 | 243 | 4.590 |
| `009` | 256.3 | 435,283 | 24 | 42 | 0.438 |
| `010` | 323.1 | 745,538 | 32 | 66 | 0.679 |
| `011` | 823.0 | 5,049,513 | 94 | 195 | 3.102 |
| `012` | 630.7 | 3,889,281 | 87 | 159 | 2.401 |
| `013` | 638.5 | 2,421,143 | 61 | 114 | 1.649 |
| `014` | 420.7 | 1,628,099 | 53 | 87 | 1.183 |
| `015` | 885.6 | 2,551,805 | 66 | 129 | 1.720 |
| `016` | 471.7 | 1,895,821 | 58 | 102 | 1.365 |
| `017` | 392.2 | 1,359,064 | 43 | 90 | 1.051 |
| `018` | 519.8 | 2,839,903 | 73 | 114 | 1.822 |
| `019` | 373.1 | 1,186,357 | 45 | 78 | 0.927 |
| `020` | 433.2 | 1,453,809 | 51 | 84 | 1.075 |
| `021` | 504.8 | 1,724,254 | 51 | 102 | 1.268 |
| `022` | 744.4 | 3,090,516 | 73 | 141 | 1.961 |
| `023` | 976.4 | 5,678,065 | 103 | 201 | 3.306 |
| `024` | 562.0 | 2,322,531 | 63 | 120 | 1.601 |
| `025` | 783.4 | 2,569,136 | 69 | 117 | 1.736 |
| `026` | 554.5 | 1,984,364 | 53 | 120 | 1.439 |
| `027` | 798.9 | 1,289,684 | 43 | 90 | 0.996 |
| `028` | 527.4 | 2,356,681 | 68 | 111 | 1.577 |
| `029` | 346.1 | 737,196 | 31 | 60 | 0.646 |
| `030` | 730.9 | 2,157,251 | 57 | 117 | 1.486 |
| `031` | 307.8 | 328,710 | 19 | 36 | 0.378 |
| `032` | 274.7 | 549,300 | 27 | 51 | 0.535 |
| `033` | 291.8 | 754,756 | 35 | 60 | 0.666 |
| `034` | 351.6 | 887,398 | 35 | 72 | 0.769 |

</details>

## 与上次全量对照

与上次全量对齐了 34 个初态，通过数从 27 变为 28。编号对应本次录像。

- 转为成功（2）　`010`、`026`
- 转为失败（1）　`004`
- 仍未通过（5）　`002`、`011`、`016`、`018`、`022`

| 范围 | 回合 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| 全部同初态 | 34 | 598.3 → 571.8（-4.4%） | 2,279,298 → 2,353,486（+3.3%） |
| 两次都通过 | 26 | 559.9 → 571.3（+2.0%） | 1,984,709 → 2,332,382（+17.5%） |

在两次都通过的 26 题中，12 题用时和 Token 都减少。

<details>
<summary>逐题核对动作、推理请求与开销</summary>

左为上次全量，右为本次。相同的值只写一次。

| 视频 | 判定 | 控制步 | 推理请求 | 秒 | Token |
| --- | --- | --- | --- | --- | --- |
| `001` | 通过 | 594 → 555 | 59 → 44 | 512.4 → 462.4 | 2,314,557 → 1,263,801 |
| `002` | 失败 | 499 → 460 | 58 → 53 | 554.1 → 495.8 | 1,997,948 → 1,605,658 |
| `003` | 通过 | 375 → 417 | 62 → 101 | 530.6 → 777.1 | 2,131,428 → 4,848,044 |
| `004` | 通过 → 失败 | 487 → 444 | 55 → 62 | 574.1 → 655.1 | 2,041,750 → 2,165,284 |
| `005` | 通过 | 1,230 → 1,093 | 108 → 116 | 1,036.1 → 1,081.1 | 6,579,533 → 7,180,884 |
| `006` | 通过 | 240 → 295 | 30 → 34 | 441.8 → 512.4 | 597,045 → 815,759 |
| `007` | 通过 | 529 → 411 | 68 → 57 | 554.0 → 455.3 | 2,854,641 → 1,872,349 |
| `008` | 通过 | 707 → 942 | 61 → 126 | 601.6 → 1,079.6 | 2,338,806 → 8,381,301 |
| `009` | 通过 | 220 → 223 | 21 → 24 | 248.8 → 256.3 | 378,198 → 435,283 |
| `010` | 失败 → 通过 | 800 → 255 | 114 → 32 | 925.2 → 323.1 | 6,343,178 → 745,538 |
| `011` | 失败 | 687 → 776 | 131 → 94 | 882.1 → 823.0 | 7,739,715 → 5,049,513 |
| `012` | 通过 | 475 → 476 | 54 → 87 | 448.2 → 630.7 | 1,695,558 → 3,889,281 |
| `013` | 通过 | 708 → 638 | 54 → 61 | 535.5 → 638.5 | 1,965,613 → 2,421,143 |
| `014` | 通过 | 294 → 300 | 59 → 53 | 466.7 → 420.7 | 2,034,276 → 1,628,099 |
| `015` | 通过 | 1,845 → 1,883 | 70 → 66 | 921.4 → 885.6 | 3,047,385 → 2,551,805 |
| `016` | 失败 | 300 → 276 | 45 → 58 | 374.0 → 471.7 | 1,294,965 → 1,895,821 |
| `017` | 通过 | 424 → 415 | 52 → 43 | 444.3 → 392.2 | 1,708,232 → 1,359,064 |
| `018` | 失败 | 214 → 326 | 55 → 73 | 382.6 → 519.8 | 1,627,579 → 2,839,903 |
| `019` | 通过 | 250 → 257 | 44 → 45 | 353.4 → 373.1 | 1,231,224 → 1,186,357 |
| `020` | 通过 | 508 → 375 | 64 → 51 | 496.3 → 433.2 | 2,250,131 → 1,453,809 |
| `021` | 通过 | 647 → 590 | 42 → 51 | 467.8 → 504.8 | 1,192,018 → 1,724,254 |
| `022` | 失败 | 695 → 674 | 59 → 73 | 1,010.4 → 744.4 | 2,286,663 → 3,090,516 |
| `023` | 通过 | 900 → 803 | 106 → 103 | 874.7 → 976.4 | 5,324,864 → 5,678,065 |
| `024` | 通过 | 539 → 518 | 55 → 63 | 501.4 → 562.0 | 1,961,672 → 2,322,531 |
| `025` | 通过 | 662 → 588 | 69 | 1,000.4 → 783.4 | 2,812,224 → 2,569,136 |
| `026` | 失败 → 通过 | 898 → 752 | 63 → 53 | 1,082.0 → 554.5 | 2,561,918 → 1,984,364 |
| `027` | 通过 | 1,043 → 1,017 | 52 → 43 | 1,204.0 → 798.9 | 1,641,982 → 1,289,684 |
| `028` | 通过 | 649 → 650 | 54 → 68 | 466.3 → 527.4 | 1,828,978 → 2,356,681 |
| `029` | 通过 | 360 → 394 | 31 | 343.0 → 346.1 | 679,726 → 737,196 |
| `030` | 通过 | 1,297 → 1,238 | 64 → 57 | 816.1 → 730.9 | 2,382,973 → 2,157,251 |
| `031` | 通过 | 472 → 471 | 24 → 19 | 316.0 → 307.8 | 472,648 → 328,710 |
| `032` | 通过 | 272 → 221 | 29 → 27 | 293.4 → 274.7 | 628,604 → 549,300 |
| `033` | 通过 | 339 → 243 | 29 → 35 | 300.9 → 291.8 | 656,111 → 754,756 |
| `034` | 通过 | 422 → 364 | 34 → 35 | 383.1 → 351.6 | 894,000 → 887,398 |

</details>

<details>
<summary>上次失败的 7 题中，本次 2 题通过</summary>

按上次录像初判分组。待判表示不能确认动作满足指令。疑似判据差异表示动作看似完成，评分另有条件。两类仍按原生失败计。

**上次执行未完 · 本次通过 1/4**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `002` | 内折两袖，再把衣摆折向肩线 | 布料松脱 | 执行未完 |
| `010` | 将碗正放并逐个套叠 | 归位预算不足 | 通过 |
| `016` | 把钥匙插到底后顺时针旋转 | 换手后步数不足 | 执行未完 |
| `022` | 把所有鸡蛋放入蛋盒并合盖 | 取放重试，未装完 | 执行未完 |

**上次待判 · 本次通过 0/2**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `011` | 先挂好耳机，再把合上的电脑竖放入架 | 入架未到位 | 执行未完 |
| `018` | 从左到右逐键敲击木琴 | 第一次接触的速度 | 疑似判据差异 |

**上次疑似判据差异 · 本次通过 1/1**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `026` | 按件数和杆长分组套入积木 | 对齐公差 | 通过 |

只比较两次正式评测。开发试跑未计入。仍未通过的原因见下方失败分析。

</details>

<details>
<summary>本轮前选定的 6 道复测题</summary>

本轮前选了 4 道失败题和 2 道已通过题。开发期在相同布局上试过这些任务。本表只列两次正式评测中对应的终局。

上次全量通过 2/6（33.3%）。本次通过 3/6（50.0%）。只列事先选定的回合，不能代表整套成绩。

| 视频 | 任务 | 上次 | 本次 | 增减秒 | 增减万 Token |
| --- | --- | --- | --- | --- | --- |
| `002` | 内折两袖，再把衣摆折向肩线 | 失败 | 执行未完成 | -58.3 | -39.2 |
| `003` | 把所有杯子逐个挂上杯架 | 通过 | 通过 | +246.5 | +271.7 |
| `010` | 将碗正放并逐个套叠 | 失败 | 通过 | -602.1 | -559.8 |
| `016` | 把钥匙插到底后顺时针旋转 | 失败 | 执行未完成 | +97.7 | +60.1 |
| `022` | 把所有鸡蛋放入蛋盒并合盖 | 失败 | 执行未完成 | -266.0 | +80.4 |
| `023` | 把所有笔按要求放进笔筒 | 通过 | 通过 | +101.7 | +35.3 |

增减为本次减上次。通过以外均按原生失败计，分类待人工复核。

</details>

<details>
<summary>哪些回合耗时或 Token 增加</summary>

列出开销增加的回合中 Token 增量最大的三题，以及时间增量最大的一题。末两列为本次减上次。

| 视频 | 判定 | 推理请求 | 图像 | 秒 | 万 Token |
| --- | --- | --- | --- | --- | --- |
| `008` | 同为成功 | 61 → 126 | 126 → 243 | +478.0 | +604.2 |
| `003` | 同为成功 | 62 → 101 | 111 → 153 | +246.5 | +271.7 |
| `012` | 同为成功 | 54 → 87 | 99 → 159 | +182.4 | +219.4 |

两版都通过的 26 个相同初态中，12 个同时缩短用时、减少 Token。每题按本次减上次计算，差值中位数为 -2.6 秒、+25,242 Token。下表是每题均值。

| 指标 | 上次 | 本次 | 变化 |
| --- | --- | --- | --- |
| 模型请求 | 53.7 | 58.0 | +4.4 |
| 程序请求 | 20.7 | 16.0 | -4.7 |
| 控制步 | 615.4 | 591.4 | -24.0 |
| 工具处理秒数 | 163.2 | 164.3 | +1.1 |
| 其余会话秒数 | 281.4 | 287.3 | +5.9 |
| 环境等开销（秒） | 115.3 | 119.7 | +4.4 |
| 缓存命中输入 | 1,922,851 | 2,267,382 | +344,531 |
| 未命中输入 | 58,705 | 61,518 | +2,813 |
| 输出 | 3,153 | 3,483 | +330 |

模型请求按用量记录统计。其余会话时间包含推理、传输与等待，无法从记录中单独拆出网络延迟。缓存命中的输入仍计入总 Token。

两版都成功的回合里，增加秒数最多的是 `008`，多用 478.0 秒。工具处理时间变化 +63.2 秒，其余会话时间变化 +407.5 秒。程序请求 21 → 12 次，控制步 707 → 942。

按相同范围比较，`008` 的 Token 增量最大（+6,042,495）。其中缓存命中输入 +5,984,233，未命中输入 +55,267，输出 +2,995。推理请求 61 → 126 次。

本套共调用 `preview` 170 次。最多的是 `005`，140 次内部操作中有 21 次预检。预检不移动机器人，仍会增加模型交互和上下文。

按实际控制段去重，规划或路径被拒 70 次，执行部分路径 222 次。动作未执行且三路图像与上次完全一致时，会省去重复图片。本轮少回传 45 张。

共发出 2,007 次推理请求，收到 1,714 份外层回执，执行 2,503 项内部操作。推理请求按服务返回的用量增量统计。工具回执含首帧，单份回执可对应多项操作。输入中有 97.3% 命中缓存。

</details>

## 失败分析

| 视频 | 初步分类 | 观察结果 | 人工复核 |
| --- | --- | --- | --- |
| `002` | 执行未完成 | 折下摆时袖子重新摊开，衣摆也未对齐肩部 | 待复核 |
| `004` | 执行未完成 | 面包已入槽，压杆没有压到位 | 待复核 |
| `011` | 执行未完成 | 耳机已挂稳，合上的电脑平放在架外 | 待复核 |
| `016` | 执行未完成 | 钥匙移到锁面后失去对准，未插入并旋转 | 待复核 |
| `018` | 判据差异 | 依次落向八键，重放时首键未达到冲击速度要求 | 待复核 |
| `022` | 执行未完成 | 四格都有蛋，但其中三枚没有完全落进凹槽 | 待复核 |

展开编号可查指令原文、失败依据和录像时间。分类只供复核，不改分。

<details><summary>002 · 内折两袖，再把衣摆折向肩线</summary>

> First fold both sleeves inward across the torso so that each cuff rests near the opposite underarm, keeping the fabric flat and untwisted. Confirm that the sleeves remain tucked in after release, then fold the lower half of the garment upward toward the shoulders, aligning the hem with the shoulder line and keeping both sleeves inside. Check and correct any incomplete, loose, or misaligned folds. Release the garment, fully open both grippers and return both arms to their initial poses. fold_clothes_random uses the same description.

双臂把袖子往衣身内折，随后尝试将下摆向上翻。翻折时衣身一起移动，两个袖口重新露出。松爪回位后衣身仍有明显褶皱，下摆没有沿肩线折平。

**复核重点**　看翻折前后两个袖口的位置，尤其是两臂放开后布料是否仍保持折叠。

录像　初态 00:00.000 · 翻折下摆 00:06.720 · 终局 00:08.960

</details>

<details><summary>004 · 插满面包片，再按下烤面包机</summary>

> Place bread slices upright into the toaster, one at a time, until every slot contains a fully seated slice. Prevent slices from slipping, falling over, or disturbing neighboring slices, and keep unused slices upright on the bread rack. Once all inserted slices are correctly positioned, press the toaster lever fully down. Confirm that the bread remains in place and the lever stays depressed. Release all objects, fully open both grippers and return both arms to their initial poses. make_toast_random uses the same description.

两个槽内各有一片面包，剩余两片留在架上。右臂按压时出现跟踪偏差，随后撤回。从原回合第 439 步恢复，执行最后 5 步前后逐项核对，入槽、剩余面包和回位均通过。只有压杆行程未超过 85%，未完成指令要求的压到底并保持。

**复核重点**　看右爪接触压杆后是否继续下行。仅凭面包没有弹出，不能确认压杆已经按到底。

从头重放时末端位姿、夹爪读数和得分一致，图像有细微差异。分项结果来自原检查点恢复后的逐步核对，仅作诊断。

录像　初态 00:00.000 · 按压面包机 00:09.800 · 终局 00:12.200

</details>

<details><summary>011 · 先挂好耳机，再把合上的电脑竖放入架</summary>

> First hang the headphones on their stand with the headband bridge resting securely on the supporting cradle, then close the laptop and place it upright in the vertical laptop rack. Confirm that the stand actually supports the headphones rather than the headphones merely leaning against it, and that the closed laptop's bottom is fully seated inside its rack. Check whether placing either object has disturbed the other, and correct any tilting or displacement. Ensure that both objects remain stably placed after release, with the headphones securely supported and the laptop standing firmly in its rack, without slipping, rocking, or tipping. Release both objects, fully open both grippers and return both arms to their initial poses. store_laptop_and_headphones_random uses the same description.

左臂把耳机挂到支架上。合盖时电脑从增高架移到桌面，双臂尝试从两侧夹取，没有把它竖起放进右侧窄架。松爪回位后，耳机仍在支架上，电脑平放在桌上。

**复核重点**　观察电脑合盖后如何滑到桌上，尤其是双臂尝试立起电脑后右侧窄架是否仍空着。

录像　初态 00:00.000 · 尝试夹起电脑 00:14.960 · 终局 00:19.480

</details>

<details><summary>016 · 把钥匙插到底后顺时针旋转</summary>

> Insert the key into the lock and turn it clockwise after confirming that it is fully seated. Turn the key to an orientation approximately 60 degrees clockwise from the keyhole's reference orientation when viewed from above. Keep the key properly oriented and inside the keyhole throughout insertion and turning, avoiding slipping out, tilting, or turning only above the opening. Correct any misalignment before continuing. Finish with the key fully inserted and remaining in its turned position. Do not withdraw it. Returning both arms to their initial poses is not required.

左臂首次夹取后钥匙落回桌面。右臂重新拿起钥匙并移至锁面，但没有把钥匙竖直送入锁孔。随后钥匙偏离锁面，末段在桌边重新调整，未在孔内顺时针转动约 60°。

**复核重点**　看右腕画面中钥匙与孔的位置，比较离开锁面前后是否仍然握稳。

录像　过程 00:04.200 · 移到锁面 00:07.240 · 终局 00:11.200

</details>

<details><summary>018 · 从左到右逐键敲击木琴</summary>

> Use the mallet to strike every xylophone key in sequence from left to right. Between consecutive strikes, raise the mallet by more than 2.5 cm relative to its height at the preceding strike. The mallet head must actually contact the intended key for each strike and leave that key before the next strike, avoiding dragging across keys, missing keys, or merging adjacent strikes. Check the mallet head's actual state and correct any displacement so that every strike in the complete sequence is distinct. Finish after striking all keys. Returning both arms to their initial poses is not required.

腕部录像显示锤头依次到达八个键。原回合检查点记录的七段抬升均超过 38 毫米，能证明抬起，不能确定接触瞬间的速度。独立重放时八个键区均检测到接触，首键触碰前锤头向下约 0.128 米/秒，未超过判分要求的 0.30 米/秒，顺序判定停在首键。指令只给出了 25 毫米的抬升要求，未给速度阈值。第五键也未单独识别出新的接触起点。仍按原判失败。

**复核重点**　同时看右侧上下两路腕部画面，检查每次敲击前后是否离开琴键，尤其是首键和第五键。

重放的末端位姿、夹爪读数与得分一致，图像存在差异。接触数据仅描述重放，原回合的判分细节无法由此确定。

录像　首键 00:02.880 · 第五键 00:07.480 · 终局 00:11.960

</details>

<details><summary>022 · 把所有鸡蛋放入蛋盒并合盖</summary>

> Transfer every egg from the basket into the egg holder, ensuring that each egg is fully inside and resting stably before closing the lid. Keep the holder open until loading is complete. If the lid closes early or an egg is displaced or pushed out, restore the holder and eggs before continuing. Confirm that all eggs are inside and that the lid is completely closed without being propped open by an egg. Fully open both grippers and return both arms to their initial poses.

俯视图能看到四格各有一枚，盒盖也合上了。检查合盖前后保存的现场，三枚蛋的中心比最低一枚高约 22 至 24 毫米。由第 669 步恢复并执行剩余 5 步，三枚蛋都未通过完整入格和高度检查，盒盖、回位通过。指令明确要求全部放稳后再合盖。

**复核重点**　先看合盖前右腕相机中的四枚蛋，再看俯视图。格子里都能看到蛋，无法据此确认每枚蛋已沉到底。

从头重放时末端位姿、夹爪读数和得分一致，图像有细微差异。分项结果来自原检查点恢复后的逐步核对，仅作诊断。

录像　初态 00:00.000 · 合盖前的四格 00:14.480 · 终局 00:17.720

</details>

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-28。训练、输入和采样方式有差异，仅供参考。

<details>
<summary>按任务类型比较成功率</summary>

右侧三列取自[官方分项成绩](https://robodojo-benchmark.com/leaderboard?bench=sim)，依次为 PyRUA-Lean ※、Riemann-RUA、HERON-WorldRUA。泛化类含随机布局。

按 [PyRUA-Lean 复测明细](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/main/integrations/xpolicylab/evaluation/robodojo_summary_official.md)，泛化只取常规布局、其余沿用原表，34 题等权重算为 47.35%、53.19 分。这里演示权重和采样变化的影响。

| 类型 | 上次全量 | 本次 | Lean ※ | Riemann | HERON |
| --- | --- | --- | --- | --- | --- |
| 泛化 | 9/12（75.0%） | 9/12（75.0%） | 43.17% | 40.67% | 73.50% |
| 精细操作 | 6/8（75.0%） | 6/8（75.0%） | 38.25% | 67.50% | 79.25% |
| 长程 | 6/8（75.0%） | 7/8（87.5%） | 43.75% | 44.50% | 80.50% |
| 记忆 | 6/6（100.0%） | 6/6（100.0%） | 68.33% | 64.67% | 98.00% |

</details>

**仿真 Agent 赛道**　[官方榜单](https://robodojo-benchmark.com/leaderboard?bench=sim)的 [2026-12-27 数据](https://robodojo-benchmark.com/data/leaderboard.generated.json)。泛化、精细操作、长程、记忆四类等权。阅读时看上文的四类等权结果。Roz 每题只跑一个布局，无法代表跨布局表现。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| GPT-6-Astra | 20.36% | 27.63 |
| PyRUA-Lean ※ | 48.37% | 53.94 |
| Riemann-RUA | 54.34% | 62.16 |
| SimplEvo ※ | 61.71% | 68.12 |
| RPent-HarnessVLA ※ | 71.81% | 76.85 |
| PyRUA-REAL ※ | 76.75% | 81.42 |
| HERON-WorldRUA | 82.81% | 85.87 |
| HyperBrain-RSI ※ | 86.13% | 89.70 |
| Galbot-RUA | 95.65% | 96.73 |

※ 榜单标记了与[现行规则](https://robodojo-benchmark.com/leaderboard/agent-rule)有差异的提交。具体限制因方法而异。这里按仿真赛道原值列示，未按观测或先验权限做排名。

**五类等权，含开放任务**　[原论文表 1](https://arxiv.org/html/2607.04434v1)覆盖 42 题。保留论文发表时的数字，列顺序统一为成功率、得分。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| OpenVLA-OFT | 0.02% | 0.21 |
| π₀.₅ | 6.91% | 11.41 |
| Hy-Embodied-0.5-VLA | 8.80% | 13.07 |

[PyRUA-Lean 项目中的官方复测](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/main/integrations/xpolicylab/evaluation/robodojo_summary_official.md)用种子 3 测了 42 题。计入开放任务后为 50.35%、55.26 分。上表 Agent 赛道只取四类，因此同一方法显示为 48.37%、53.94 分。

## 复现

从[本轮代码](https://github.com/AlvinAi96/Roz/tree/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)运行，保持 `gpt-6.3-astra`、`medium`、`hybrid` 和默认信息权限。

按[环境准备](../../scripts/robodojo/README.md)固定资产与依赖，完成 `prepare`。先检查第 1 题，再按[清单](../../configs/robodojo/tasks.json)执行至第 34 题。同一工作目录顺序执行。

```bash
export ROZ_POLICY_MODE=hybrid
"$PY" -B "$RUN" smoke
"$PY" -B "$RUN" run --task 1
"$PY" -B "$RUN" summary
```
