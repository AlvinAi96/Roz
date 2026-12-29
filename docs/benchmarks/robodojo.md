# RoboDojo

[实验总览](README.md) · [逐题录像](#逐题结果) · [失败分析](#失败分析) · [同类项目](#同类项目) · [复现](#复现)

**环境判定 28/34（82.35%）**　·　**四类等权 84.38%**　·　[6 题待复核](#失败分析)

平均每回合 571.8 秒、2,353,486 Token，估价 1.561 美元。

模型为 `gpt-6.3-astra`，推理强度为 `medium`，混合使用工具调用和短程序。

## 基准介绍

双臂机器人要完成折衣、拧螺母、整理桌面等任务。有些任务还要求记住物体被遮挡前的位置。

**基准官方介绍：**[项目](https://github.com/RoboDojo-Benchmark/RoboDojo) · [论文](https://arxiv.org/html/2607.04434v1) · [评测规则](https://robodojo-benchmark.com/leaderboard/protocol)

| 项&#8288;目 | 说&#8288;明 |
| --- | --- |
| 硬件平台 | ARX X5 双臂，关节位置控制 |
| 仿真环境 | Isaac Sim 6.0.0.1，使用[兼容补丁](../../scripts/robodojo/README.md) |
| 可用观测 | 头部和左右手腕的 RGB 图像、相机标定和关节反馈。通过不同视角中的同一点估算空间位置 |
| 任务规模 | 仿真共 42 题。泛化 12 题、精细操作 8 题、长程 8 题、记忆 6 题、开放任务 8 题 |

## 评测方法

**官方评测**　[Agent Track](https://robodojo-benchmark.com/leaderboard/agent-rule)只计前四类，共 34 题，每类占 25%。只要求一个评测种子，仍需覆盖多个公开布局，由官方用[隐藏布局复核](https://robodojo-benchmark.com/leaderboard/protocol)。

**Roz 评测**　按 Agent Track 的 34 题清单逐题执行。每题只跑一次，种子 `0`、布局 `0`。`align_blocks` 仅用于自检，不计分。

- **上限**　外层请求和内部操作各 250 次，每段动作最多 20 个控制步，模型会话 1,800 秒。
- **判分**　按[环境回执](../../scripts/robodojo/run.py)的 `success` 判断成败。`score` 换算为百分制，部分完成也能得分。
- **运行**　2026 年 12 月 28 日 23:21 至 29 日 05:18（上海时间），34 题均为首次完整执行，无补测。

**仅供工程参考。** 开发时曾根据部分相同布局的试跑和检查点改进夹爪控制与路径规划，不符合[参榜规则第 3 节](https://robodojo-benchmark.com/leaderboard/agent-rule)。本次固定代码后在本地测试，未经官方隐藏布局核验。

[基准实现](../../src/roz/benchmarks/robodojo/README.md) · [任务清单](../../configs/robodojo/tasks.json) · [预算与初态](../../configs/robodojo/run.json) · [允许的工具](../../configs/robodojo/tools.json)

## 结果汇总

| 任&#8288;务&#8288;类&#8288;型 | 本&#8288;组&#8288;首&#8288;题&#8288;指&#8288;令 | 首&#8288;题&#8288;编&#8288;号 | 环&#8288;境&#8288;判&#8288;定 | 平&#8288;均&#8288;得&#8288;分 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | ---: | --- |
| 泛化 | 把数字牌排成最大数 | `001` | 9/12（75.0%） | 80.83 | 9 题成功¹，3 题待复核 |
| 精细操作 | 按层搭好支架、木板及三角块 | `013` | 6/8（75.0%） | 76.88 | 6 题成功¹，2 题待复核 |
| 长程 | 按类别把所有物品分篮放置 | `021` | 7/8（87.5%） | 88.75 | 7 题成功¹，1 题待复核 |
| 记忆 | 记住颜色，盖杯后按红绿蓝顺序揭开 | `029` | 6/6（100.0%） | 100.00 | 6 题成功¹ |

- **按题等权**　34 题中通过 28 题，成功率 **82.35%**，平均得分 **85.15**。实验总览按此统计。
- **按类等权**　四类成功率取平均，即（75% + 75% + 87.5% + 100%）÷ 4 = **84.38%**，平均得分 **86.61**。下文与同类项目对照时使用这一口径。

**成功¹** 表示沿用环境原判，共 28 题。其余 [6 题](#失败分析)待人工复核。

## 逐题结果

点击任务指令可查原文，点击 **MP4** 即可观看，无需登录飞书。左侧是头部相机，右上是左腕，右下是右腕。

**1 倍速播放不含模型推理等待。** 为方便复核，三路原片合成时已放慢 6.25 倍，末帧停留 1 秒。第 `001` 题录像长 20.24 秒，实际耗时 462.4 秒。

| 类&#8288;型 | 布&#8288;局 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 得&#8288;分 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| 泛化 | 0 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 通过 | [MP4](https://my.feishu.cn/file/PeOFbxbdCokYq5xWBMHc4Ma2nqc) | 100.00 | 成功¹ |
| 泛化 | 0 | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) | `002` | 失败 | [MP4](https://my.feishu.cn/file/PNLgbJnDjokIeZxkpHkczm3Znje) | 0.00 | 待复核 |
| 泛化 | 0 | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) | `003` | 通过 | [MP4](https://my.feishu.cn/file/RV8UbOYfVoiYwQxICvmcqvH4nPb) | 100.00 | 成功¹ |
| 泛化 | 0 | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) | `004` | 失败 | [MP4](https://my.feishu.cn/file/D2tgb0Bzno9Oeix1EwncY5RHnhg) | 50.00 | 待复核 |
| 泛化 | 0 | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) | `005` | 通过 | [MP4](https://my.feishu.cn/file/EaPNbeq7uof905xnJdhcua98nBL) | 100.00 | 成功¹ |
| 泛化 | 0 | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) | `006` | 通过 | [MP4](https://my.feishu.cn/file/Sy2LbjB4aoAu6vx4LzacCvUenfd) | 100.00 | 成功¹ |
| 泛化 | 0 | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) | `007` | 通过 | [MP4](https://my.feishu.cn/file/BvZBb98OgoR9M6xT5QUcGaI8nzf) | 100.00 | 成功¹ |
| 泛化 | 0 | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) | `008` | 通过 | [MP4](https://my.feishu.cn/file/Lafmb0SlMomY1RxHRsPc5zqOnrd) | 100.00 | 成功¹ |
| 泛化 | 0 | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) | `009` | 通过 | [MP4](https://my.feishu.cn/file/T0LQbpiNNoaGQkxzHKHcSwVxnsc) | 100.00 | 成功¹ |
| 泛化 | 0 | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) | `010` | 通过 | [MP4](https://my.feishu.cn/file/Ee3ibItioor7fSxKWfqcL8r2nEh) | 100.00 | 成功¹ |
| 泛化 | 0 | [先挂好耳机，再把合上的电脑竖放入架](../../configs/robodojo/tasks.json#L88) | `011` | 失败 | [MP4](https://my.feishu.cn/file/TgNbbCimzo1i7rxSJjvc9y5Snxe) | 20.00 | 待复核 |
| 泛化 | 0 | [用刷子把目标物扫进簸箕](../../configs/robodojo/tasks.json#L96) | `012` | 通过 | [MP4](https://my.feishu.cn/file/DzjBbExQPoE9r9xeqOYcyYypn9b) | 100.00 | 成功¹ |
| 精细操作 | 0 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) | `013` | 通过 | [MP4](https://my.feishu.cn/file/UTNSbERm3oeW6AxOFYvc1hbdnAg) | 100.00 | 成功¹ |
| 精细操作 | 0 | [取出硬币并投入储钱罐](../../configs/robodojo/tasks.json#L112) | `014` | 通过 | [MP4](https://my.feishu.cn/file/O24BbTgJwogqPgxVayacBze1nnb) | 100.00 | 成功¹ |
| 精细操作 | 0 | [按颜色配对并拧紧螺母](../../configs/robodojo/tasks.json#L120) | `015` | 通过 | [MP4](https://my.feishu.cn/file/GZ1SbZebEoAHWxxG4zTc6VkKnSd) | 100.00 | 成功¹ |
| 精细操作 | 0 | [把钥匙插到底后顺时针旋转](../../configs/robodojo/tasks.json#L128) | `016` | 失败 | [MP4](https://my.feishu.cn/file/BWecbt42SorzB0x1z5wcPVKBn0q) | 15.00 | 待复核 |
| 精细操作 | 0 | [把所有试管逐根竖直插入架内](../../configs/robodojo/tasks.json#L136) | `017` | 通过 | [MP4](https://my.feishu.cn/file/Q1ckbr3InoymZgxtLmjcT3jonpg) | 100.00 | 成功¹ |
| 精细操作 | 0 | [从左到右逐键敲击木琴](../../configs/robodojo/tasks.json#L144) | `018` | 失败 | [MP4](https://my.feishu.cn/file/DbOCbLWEjopImPxSSETcWk8ZnZb) | 0.00 | 待复核 |
| 精细操作 | 0 | [将充电器完全插入指定插孔](../../configs/robodojo/tasks.json#L152) | `019` | 通过 | [MP4](https://my.feishu.cn/file/ToASbRGAxoUhFnxUwmhcBp4Pnbh) | 100.00 | 成功¹ |
| 精细操作 | 0 | [将杯中所有小球倒入花瓶](../../configs/robodojo/tasks.json#L160) | `020` | 通过 | [MP4](https://my.feishu.cn/file/C65Rb4qOgoUZGmx3qIecuQIcnzg) | 100.00 | 成功¹ |
| 长程 | 0 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) | `021` | 通过 | [MP4](https://my.feishu.cn/file/Ayjzb1gCYo4lLyxsOSXcScqjnHd) | 100.00 | 成功¹ |
| 长程 | 0 | [把所有鸡蛋放入蛋盒并合盖](../../configs/robodojo/tasks.json#L176) | `022` | 失败 | [MP4](https://my.feishu.cn/file/Uqy0bWvKio1g5OxKY6GcvYYbnQg) | 10.00 | 待复核 |
| 长程 | 0 | [把所有笔按要求放进笔筒](../../configs/robodojo/tasks.json#L184) | `023` | 通过 | [MP4](https://my.feishu.cn/file/YmoTb6ZnpogABMxFPNRc54BwnHe) | 100.00 | 成功¹ |
| 长程 | 0 | [看对方出牌，翻开匹配的三张牌杠牌](../../configs/robodojo/tasks.json#L192) | `024` | 通过 | [MP4](https://my.feishu.cn/file/JbS5brspLodATCxaFWtcrn1Undb) | 100.00 | 成功¹ |
| 长程 | 0 | [将闹钟、摆件、鼠标和键盘放到指定位置](../../configs/robodojo/tasks.json#L200) | `025` | 通过 | [MP4](https://my.feishu.cn/file/Trwgbc4sAoiLzaxvKvmcESz7nyh) | 100.00 | 成功¹ |
| 长程 | 0 | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) | `026` | 通过 | [MP4](https://my.feishu.cn/file/TGAqb1XL6oDzqgxlt3IcNIX3nre) | 100.00 | 成功¹ |
| 长程 | 0 | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) | `027` | 通过 | [MP4](https://my.feishu.cn/file/OGtRbNkPeoCw78xzbCtccQu7nLc) | 100.00 | 成功¹ |
| 长程 | 0 | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) | `028` | 通过 | [MP4](https://my.feishu.cn/file/MgAcbHEWloIYSFxV9bccOzT6nrc) | 100.00 | 成功¹ |
| 记忆 | 0 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 通过 | [MP4](https://my.feishu.cn/file/W1YobZuh0opYGvxTbCKc28q5nyg) | 100.00 | 成功¹ |
| 记忆 | 0 | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) | `030` | 通过 | [MP4](https://my.feishu.cn/file/OsVYbmFUlozLjoxZlG0cfEHxnOd) | 100.00 | 成功¹ |
| 记忆 | 0 | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) | `031` | 通过 | [MP4](https://my.feishu.cn/file/X3D0b20UHobQC8xTf0wcvFRwnze) | 100.00 | 成功¹ |
| 记忆 | 0 | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) | `032` | 通过 | [MP4](https://my.feishu.cn/file/AnBebsCfponpYJxLLiMckaxlnBb) | 100.00 | 成功¹ |
| 记忆 | 0 | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) | `033` | 通过 | [MP4](https://my.feishu.cn/file/YKNabmTLAozGkOxEKQ2caGATnmd) | 100.00 | 成功¹ |
| 记忆 | 0 | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) | `034` | 通过 | [MP4](https://my.feishu.cn/file/JIPTbicsgomOFgxdqP6coqngnJw) | 100.00 | 成功¹ |

<details>
<summary>任务名和指令原文</summary>

| 编&#8288;号 | 任&#8288;务&#8288;名 | 指&#8288;令&#8288;原&#8288;文 |
| --- | --- | --- |
| `001` | `arrange_largest_number` | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) |
| `002` | `fold_clothes` | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) |
| `003` | `hang_mugs` | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) |
| `004` | `make_toast` | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) |
| `005` | `pack_objects_into_box` | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) |
| `006` | `pour_liquid_into_cup` | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) |
| `007` | `push_T` | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) |
| `008` | `sort_nesting_dolls_by_size` | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) |
| `009` | `stack_blocks` | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) |
| `010` | `stack_bowls` | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) |
| `011` | `store_laptop_and_headphones` | [先挂好耳机，再把合上的电脑竖放入架](../../configs/robodojo/tasks.json#L88) |
| `012` | `sweep_blocks` | [用刷子把目标物扫进簸箕](../../configs/robodojo/tasks.json#L96) |
| `013` | `build_tower` | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) |
| `014` | `deposit_coin` | [取出硬币并投入储钱罐](../../configs/robodojo/tasks.json#L112) |
| `015` | `fasten_screws` | [按颜色配对并拧紧螺母](../../configs/robodojo/tasks.json#L120) |
| `016` | `insert_key` | [把钥匙插到底后顺时针旋转](../../configs/robodojo/tasks.json#L128) |
| `017` | `insert_tubes` | [把所有试管逐根竖直插入架内](../../configs/robodojo/tasks.json#L136) |
| `018` | `play_Xylophone` | [从左到右逐键敲击木琴](../../configs/robodojo/tasks.json#L144) |
| `019` | `plug_in_charger` | [将充电器完全插入指定插孔](../../configs/robodojo/tasks.json#L152) |
| `020` | `pour_balls_into_vase` | [将杯中所有小球倒入花瓶](../../configs/robodojo/tasks.json#L160) |
| `021` | `classify_objects` | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) |
| `022` | `fill_egg_holder` | [把所有鸡蛋放入蛋盒并合盖](../../configs/robodojo/tasks.json#L176) |
| `023` | `fill_pen_holder` | [把所有笔按要求放进笔筒](../../configs/robodojo/tasks.json#L184) |
| `024` | `make_kong` | [看对方出牌，翻开匹配的三张牌杠牌](../../configs/robodojo/tasks.json#L192) |
| `025` | `organize_table` | [将闹钟、摆件、鼠标和键盘放到指定位置](../../configs/robodojo/tasks.json#L200) |
| `026` | `play_stacking_toy` | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) |
| `027` | `play_tic_tac_toe` | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) |
| `028` | `put_bottles_into_dustbin` | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) |
| `029` | `cover_blocks` | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) |
| `030` | `imitate_sorting_sequence` | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) |
| `031` | `match_and_pick_from_conveyor` | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) |
| `032` | `press_by_number` | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) |
| `033` | `swap_T` | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) |
| `034` | `swap_blocks` | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) |

</details>

<details>
<summary>逐题片长、总耗时、Token 和估价</summary>

- **片长**　[合成录像](../../scripts/robodojo/render.py)每秒 25 帧，平均 15.8 秒。原片按步采样，不能用片长推算仿真耗时。
- **总耗时**　从进程启动到退出，含环境启动、模型推理、感知、规划和动作执行，不含事后合成录像。平均 571.8 秒。

推理请求按服务回执计数。Token 为输入与输出之和，缓存输入已含在输入内。[估价](README.md#费用怎么算)不代表实付。

| 编&#8288;号 | 片&#8288;长&#8288;（秒） | 总&#8288;耗&#8288;时&#8288;（秒） | Token | 推&#8288;理&#8288;请&#8288;求 | 图&#8288;像 | 估&#8288;价&nbsp;$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `001` | 20.24 | 462.4 | 1,263,801 | 44 | 87 | 1.037 |
| `002` | 9.00 | 495.8 | 1,605,658 | 53 | 96 | 1.164 |
| `003` | 14.76 | 777.1 | 4,848,044 | 101 | 153 | 2.868 |
| `004` | 12.24 | 655.1 | 2,165,284 | 62 | 117 | 1.553 |
| `005` | 25.76 | 1,081.1 | 7,180,884 | 116 | 228 | 4.091 |
| `006` | 6.76 | 512.4 | 815,759 | 34 | 69 | 0.686 |
| `007` | 18.76 | 455.3 | 1,872,349 | 57 | 93 | 1.319 |
| `008` | 24.76 | 1,079.6 | 8,381,301 | 126 | 243 | 4.590 |
| `009` | 8.52 | 256.3 | 435,283 | 24 | 42 | 0.438 |
| `010` | 7.76 | 323.1 | 745,538 | 32 | 66 | 0.679 |
| `011` | 19.52 | 823.0 | 5,049,513 | 94 | 195 | 3.102 |
| `012` | 13.76 | 630.7 | 3,889,281 | 87 | 159 | 2.401 |
| `013` | 22.76 | 638.5 | 2,421,143 | 61 | 114 | 1.649 |
| `014` | 9.00 | 420.7 | 1,628,099 | 53 | 87 | 1.183 |
| `015` | 37.00 | 885.6 | 2,551,805 | 66 | 129 | 1.720 |
| `016` | 11.24 | 471.7 | 1,895,821 | 58 | 102 | 1.365 |
| `017` | 12.00 | 392.2 | 1,359,064 | 43 | 90 | 1.051 |
| `018` | 12.00 | 519.8 | 2,839,903 | 73 | 114 | 1.822 |
| `019` | 8.24 | 373.1 | 1,186,357 | 45 | 78 | 0.927 |
| `020` | 10.00 | 433.2 | 1,453,809 | 51 | 84 | 1.075 |
| `021` | 18.52 | 504.8 | 1,724,254 | 51 | 102 | 1.268 |
| `022` | 17.76 | 744.4 | 3,090,516 | 73 | 141 | 1.961 |
| `023` | 19.00 | 976.4 | 5,678,065 | 103 | 201 | 3.306 |
| `024` | 14.00 | 562.0 | 2,322,531 | 63 | 120 | 1.601 |
| `025` | 22.24 | 783.4 | 2,569,136 | 69 | 117 | 1.736 |
| `026` | 24.52 | 554.5 | 1,984,364 | 53 | 120 | 1.439 |
| `027` | 22.52 | 798.9 | 1,289,684 | 43 | 90 | 0.996 |
| `028` | 15.76 | 527.4 | 2,356,681 | 68 | 111 | 1.577 |
| `029` | 15.76 | 346.1 | 737,196 | 31 | 60 | 0.646 |
| `030` | 25.76 | 730.9 | 2,157,251 | 57 | 117 | 1.486 |
| `031` | 7.76 | 307.8 | 328,710 | 19 | 36 | 0.378 |
| `032` | 13.00 | 274.7 | 549,300 | 27 | 51 | 0.535 |
| `033` | 6.52 | 291.8 | 754,756 | 35 | 60 | 0.666 |
| `034` | 11.24 | 351.6 | 887,398 | 35 | 72 | 0.769 |

</details>

## 失败分析

5 题执行未完成。`018` 敲木琴可能存在指令与判据差异，建议重点看首键和第五键。以下分类只供复核，不改分。

| 编&#8288;号 | 初&#8288;步&#8288;分&#8288;类 | 观&#8288;察&#8288;结&#8288;果 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- |
| `002` | 执行未完成 | 折下摆时袖子重新摊开，衣摆也未对齐肩部 | 待复核 |
| `004` | 执行未完成 | 面包已入槽，压杆没有压到位 | 待复核 |
| `011` | 执行未完成 | 耳机已挂稳，合上的电脑平放在架外 | 待复核 |
| `016` | 执行未完成 | 钥匙移到锁面后失去对准，未插入并旋转 | 待复核 |
| `018` | 判据差异 | 依次落向八键，重放时首键未达到冲击速度要求 | 待复核 |
| `022` | 执行未完成 | 四格都有蛋，但其中三枚没有完全落进凹槽 | 待复核 |

展开下方编号可查指令原文、判定依据和录像时间点。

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

只看泛化、精细操作、长程和记忆四类，不含开放任务。成功率和得分都按四类等权。Roz 每题只测布局 `0`，其他项目覆盖更多布局，**仅供参考，不能据此排名**。

数据取自 [RoboDojo 仿真榜单](https://robodojo-benchmark.com/leaderboard?bench=sim)和 [2026 年 12 月 28 日的分项数据](https://robodojo-benchmark.com/data/leaderboard.generated.json)。成功率看整题是否通过，得分还计入部分进度，满分 100。

### VLA · 视觉语言动作模型

这类模型根据图像和指令预测动作。下表取榜单的 `Avg. (w/o Open)`，覆盖同样四类任务。[现行规则](https://robodojo-benchmark.com/leaderboard/protocol)要求 VLA 评测使用三个种子。

| 任&#8288;务&#8288;类&#8288;型 | Roz | OpenVLA-&#8288;OFT | π₀.₅ | X-&#8288;VLA | Hy-&#8288;VLA | G0.5 | PhysBrain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 泛化 | 75.00% | 0.00% | 8.17% | 6.78% | 8.39% | 12.83% | 47.39% |
| 精细操作 | 75.00% | 0.00% | 5.50% | 12.00% | 8.00% | 20.42% | 44.75% |
| 长程 | 87.50% | 0.00% | 14.67% | 9.75% | 14.92% | 32.25% | 44.92% |
| 记忆 | 100.00% | 0.00% | 4.67% | 3.56% | 12.11% | 7.33% | 64.00% |
| **总成功率** | **84.38%** | **0.00%** | **8.25%** | **8.02%** | **10.86%** | **18.21%** | **50.27%** |
| 平均得分 | 86.61 | 0.24 | 13.80 | 12.52 | 16.17 | 24.86 | 56.00 |

- [OpenVLA-OFT](https://github.com/moojink/openvla-oft) 基于 OpenVLA 并行预测一段连续动作。四类成功率为 0%，部分进度仍得 0.24 分。
- [π₀.₅](https://arxiv.org/abs/2504.16054) 联合学习高层子任务和低层动作，榜单名称为 `Pi-05`。
- [X-VLA](https://github.com/2toinf/X-VLA) 用可学习的提示向量适配不同机器人。
- [Hy-VLA](https://github.com/Tencent-Hunyuan/Hy-Embodied-0.5-VLA) 用一个模块理解图像和语言，另一个模块生成连续动作。
- [GalaxeaVLA G0.5](https://github.com/OpenGalaxea/GalaxeaVLA) 把推理和动作放在同一序列中生成。
- [PhysBrain-1.5-VLA-3B](https://github.com/DeepCybo-PhysAI/PhysBrain-1.5-VLA-3B) 根据多路图像、指令和机器人状态预测双臂关节位置。

### RUA · 机器人智能体

智能体通过工具或程序控制机器人。下表按 [Agent Track](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) 的 34 题统计。除 Roz 外，均为榜单未标星的参评版本。日期取该版本首次上榜时间，Roz 填写计划首发日期。

| 方&#8288;法 | 基&#8288;模 | 最&#8288;早&#8288;发&#8288;布&#8288;时&#8288;间 | 成&#8288;功&#8288;率 | 平&#8288;均&#8288;得&#8288;分 | 平&#8288;均&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;耗&#8288;时 | 每&#8288;题&#8288;评&#8288;测 |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| [Roz](#逐题结果) | GPT-6.3&nbsp;Astra<br>`medium` | 2026-12-31<br>（计划） | 84.38% | 86.61 | 2,349,897 | 571.8&nbsp;秒 | 1&nbsp;个布局 |
| [Galbot-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) | GPT-&#8288;6.3&nbsp;Astra | [2026-12-27](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) | 95.65% | 96.73 | — | — | 多个布局 |
| [KnowinAgent-&#8288;Uni&nbsp;Lite](https://robodojo-benchmark.com/leaderboard/rollouts/KnowinAgent?bench=sim) | GPT-&#8288;6.3&nbsp;Astra | [2026-12-17](https://robodojo-benchmark.com/leaderboard/rollouts/KnowinAgent?bench=sim) | 83.69% | 85.45 | — | — | 50&nbsp;回合 |
| [HERON-&#8288;WorldRUA](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | [2026-12-15](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) | 82.81% | 85.87 | — | — | 多个布局 |
| [SOLVE-&#8288;Base](https://robodojo-benchmark.com/leaderboard/rollouts/SOLVE?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | [2026-12-15](https://robodojo-benchmark.com/leaderboard/rollouts/SOLVE?bench=sim) | 69.52% | 74.78 | — | — | 多个布局 |
| [Riemann-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Riemann-RUA?bench=sim) | Riemann-&#8288;RUA-&#8288;27B | [2026-12-21](https://robodojo-benchmark.com/leaderboard/rollouts/Riemann-RUA?bench=sim) | 54.34% | 62.16 | — | — | 多个布局 |
| [ActBridge&nbsp;v1.0](https://robodojo-benchmark.com/leaderboard/rollouts/ActBridge_Agent?bench=sim) | GPT-&#8288;6.2&nbsp;Sol | [2026-12-16](https://robodojo-benchmark.com/leaderboard/rollouts/ActBridge_Agent?bench=sim) | 29.21% | 43.48 | — | — | 多个布局 |
| [GPT-6&nbsp;Astra](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | [2026-09-16](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | 20.36% | 27.63 | — | — | 多个布局 |

“—”表示榜单未给出同批次的单回合均值。Roz 按全部 34 回合统计，输入含缓存，加上输出后平均为 2,353,486&nbsp;Token。

- **Roz** 可直接调工具，也可写短程序。通过两路相机中对应的像素估算目标位置。
- [Galbot-RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) 是银河通用的双臂智能体，四类成功率均超过 90%。
- [KnowinAgent-Uni Lite](https://github.com/Robo-Harness/KnowinAgent-for-RoboDojo) 根据多视角图像估算深度，逐回合编写程序。[报告](https://arxiv.org/html/2612.01893v2)中用种子 `3` 测了 1,700 回合。
- [HERON-WorldRUA](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) 在记忆类的成功率为 98%。[Preview 论文](https://arxiv.org/html/2612.29099v1)介绍了如何跟踪物体和修正接触偏差，所用基模与榜单版不同。
- [SOLVE-Base](https://serenos.github.io/solve-website/) 让模型指定一系列关键位姿，控制器负责在这些位姿之间移动。
- [Riemann-RUA](https://github.com/bl-wang1/Riemann-RUA) 使用冻结的 27B 模型，根据 RGB 图像生成控制代码。
- [ActBridge v1.0](https://www.prnasia.com/story/561364-1.shtml) 在执行中检查动作结果，让模型根据反馈调整下一步。
- [GPT-6 Astra](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) 是 RoboDojo 团队提供的基线，可用来对照各智能体的表现。

<details>
<summary>按任务类型对照各智能体的成功率</summary>

| 方&#8288;法 | 泛&#8288;化 | 精&#8288;细&#8288;操&#8288;作 | 长&#8288;程 | 记&#8288;忆 |
| --- | ---: | ---: | ---: | ---: |
| **Roz** | **75.00%** | **75.00%** | **87.50%** | **100.00%** |
| Galbot-&#8288;RUA | 93.83% | 97.50% | 92.25% | 99.00% |
| KnowinAgent-&#8288;Uni&nbsp;Lite | 79.33% | 81.00% | 83.75% | 90.67% |
| HERON-&#8288;WorldRUA | 73.50% | 79.25% | 80.50% | 98.00% |
| SOLVE-&#8288;Base | 63.67% | 59.00% | 62.75% | 92.67% |
| Riemann-&#8288;RUA | 40.67% | 67.50% | 44.50% | 64.67% |
| ActBridge&nbsp;v1.0 | 25.00% | 14.75% | 10.75% | 66.33% |
| GPT-6&nbsp;Astra | 30.50% | 4.00% | 8.25% | 38.67% |

</details>

<details>
<summary>另 8 个官方标星项目（规则有差异）</summary>

[官方标星](https://robodojo-benchmark.com/leaderboard?bench=sim#agent)表示提交与[现行规则](https://robodojo-benchmark.com/leaderboard/agent-rule)有差异，不参与正式排名。这里只列四类结果。`SOLVE` 和 `SOLVE-Base` 是不同的参评版本。

| 方&#8288;法 | 基&#8288;模 | 成&#8288;功&#8288;率 | 平&#8288;均&#8288;得&#8288;分 | 泛&#8288;化 | 精&#8288;细&#8288;操&#8288;作 | 长&#8288;程 | 记&#8288;忆 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [HexaShell](https://robodojo-benchmark.com/leaderboard/rollouts/HexaShell_1_5?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | 87.52% | 89.80 | 80.00% | 84.00% | 86.75% | 99.33% |
| [HyperBrain-&#8288;RSI](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6.2&nbsp;Astra | 86.13% | 89.70 | 79.50% | 84.25% | 82.75% | 98.00% |
| [Mibot-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Mibot_RSI?bench=sim) | GPT-&#8288;6&nbsp;Astra | 79.33% | 83.95 | 69.84% | 73.50% | 77.00% | 97.00% |
| [PyRUA-&#8288;REAL](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 76.75% | 81.42 | 55.33% | 92.00% | 73.00% | 86.67% |
| [SOLVE](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 74.96% | 79.50 | 63.02% | 81.50% | 61.00% | 94.33% |
| [RPent-&#8288;HarnessVLA](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6.2&nbsp;Astra | 71.81% | 76.85 | 68.50% | 74.25% | 65.50% | 79.00% |
| [SimplEvo](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 61.71% | 68.12 | 52.17% | 60.75% | 51.25% | 82.67% |
| [PyRUA-&#8288;Lean](https://robodojo-benchmark.com/leaderboard/rollouts/PyRUA_Lean?bench=sim) | GPT-&#8288;6&nbsp;Astra | 48.37% | 53.94 | 43.17% | 38.25% | 43.75% | 68.33% |

</details>

## 复现

按[版本说明](README.md#复现实验)检出 `c198b64`，保留默认模型、推理强度和信息权限。按[环境准备](../../scripts/robodojo/README.md#环境)安装依赖、下载资产并完成 `prepare`。

在同一终端的 Roz 根目录执行。沿用准备阶段设置的 `PY`、`RUN` 和 `WORK`。仿真前须按[运行说明](../../scripts/robodojo/README.md)确认 Isaac Sim 许可，在线任务会消耗模型额度。

```bash
# 启用工具调用和短程序混用的模式。
export ROZ_POLICY_MODE=hybrid

# 离线核对 34 条任务指令和评测代码摘要。
"$PY" -B "$RUN" check

# 运行不计分的 align_blocks 自检，确认仿真与控制正常。
"$PY" -B "$RUN" smoke

# 在线运行第 001 题，把数字牌排成最大数。
"$PY" -B "$RUN" run --task 1

# 将头部和双腕录像合成为同款复核视频，输出文件须不存在。
"$PY" -B scripts/robodojo/render.py --run "$WORK/runs/arrange_largest_number" --out "$WORK/review/001.mp4"
```

核对首题后，如需复现全部 34 题，在同一工作目录继续。单独跑某题可把 `--task 1` 改成[清单](../../configs/robodojo/tasks.json)中对应的编号（1–34）。

```bash
# 顺序执行其余任务，跳过已有核验结果的回合。
"$PY" -B "$RUN" run --all

# 核对动作、录像和原生判定，汇总按题等权的成功率和平均得分。
"$PY" -B "$RUN" summary
```

本批记录的汇总为 `Verified 34 /34`、`Success 82.35%, mean 85.15`。只跑部分任务时，`summary` 会显示 `Incomplete`。
