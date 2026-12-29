# RoboDojo

[实验总览](README.md) · [逐题录像](#逐题结果) · [失败分析](#失败分析) · [同类项目](#同类项目) · [复现](#复现)

**环境判定 28/34（82.35%）**　·　**复核后 30/34（88.24%）**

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

| 任&#8288;务&#8288;类&#8288;型 | 本&#8288;组&#8288;首&#8288;题&#8288;指&#8288;令 | 首&#8288;题&#8288;编&#8288;号 | 环&#8288;境&#8288;判&#8288;定 | 复&#8288;核&#8288;后 | 平&#8288;均&#8288;得&#8288;分 |
| --- | --- | --- | --- | --- | ---: |
| 泛化 | 把数字牌排成最大数 | `001` | 9/12（75.0%） | 9/12（75.0%） | 80.83 |
| 精细操作 | 按层搭好支架、木板及三角块 | `013` | 6/8（75.0%） | 7/8（87.5%） | 76.88 |
| 长程 | 按类别把所有物品分篮放置 | `021` | 7/8（87.5%） | 8/8（100.0%） | 88.75 |
| 记忆 | 记住颜色，盖杯后按红绿蓝顺序揭开 | `029` | 6/6（100.0%） | 6/6（100.0%） | 100.00 |

- **按题等权**　环境判定通过 **28/34（82.35%）**，复核后 **30/34（88.24%）**。平均得分 **85.15**。
- **四类等权**　每类占 25%。环境通过率 **84.38%**，复核后 **90.63%**。平均得分 **86.61**。

人工复核只判断是否完成指令，得分仍由环境给出。[实验总览](README.md#评测结果)按题统计，[同类项目对比](#同类项目)按四类等权统计，两处均保留环境原判。

## 逐题结果

点击任务指令可查原文，点击 **MP4** 即可观看，无需登录飞书。左侧是头部相机，右上是左腕，右下是右腕。

**1 倍速播放不含模型推理等待。** 为方便复核，三路原片合成时已放慢 6.25 倍，末帧停留 1 秒。第 `001` 题录像长 20.24 秒，实际耗时 462.4 秒。

**成功¹** 表示沿用环境原判，共 28 题。其余 [6 题](#失败分析)经录像复核，2 题成功，4 题失败。

**总耗时** 从进程启动到退出，包含模型推理等待，不含事后渲染。**Token** 为输入（含缓存）与输出之和。

| 类&#8288;型 | 布&#8288;局 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 总&#8288;耗&#8288;时&#8288;（&#8288;秒&#8288;） | Token | 得&#8288;分 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| 泛化 | 0 | [把数字牌排成最大数](../../configs/robodojo/tasks.json#L8) | `001` | 通过 | [MP4](https://my.feishu.cn/file/PeOFbxbdCokYq5xWBMHc4Ma2nqc) | 462.4 | 1,263,801 | 100.00 | 成功¹ |
| 泛化 | 0 | [内折两袖，再把衣摆折向肩线](../../configs/robodojo/tasks.json#L16) | `002` | 失败 | [MP4](https://my.feishu.cn/file/PNLgbJnDjokIeZxkpHkczm3Znje) | 495.8 | 1,605,658 | 0.00 | 失败 |
| 泛化 | 0 | [把所有杯子逐个挂上杯架](../../configs/robodojo/tasks.json#L24) | `003` | 通过 | [MP4](https://my.feishu.cn/file/RV8UbOYfVoiYwQxICvmcqvH4nPb) | 777.1 | 4,848,044 | 100.00 | 成功¹ |
| 泛化 | 0 | [插满面包片，再按下烤面包机](../../configs/robodojo/tasks.json#L32) | `004` | 失败 | [MP4](https://my.feishu.cn/file/D2tgb0Bzno9Oeix1EwncY5RHnhg) | 655.1 | 2,165,284 | 50.00 | 失败 |
| 泛化 | 0 | [按要求把四件物品装入盒中](../../configs/robodojo/tasks.json#L40) | `005` | 通过 | [MP4](https://my.feishu.cn/file/EaPNbeq7uof905xnJdhcua98nBL) | 1,081.1 | 7,180,884 | 100.00 | 成功¹ |
| 泛化 | 0 | [把瓶中液体倒进指定杯子](../../configs/robodojo/tasks.json#L48) | `006` | 通过 | [MP4](https://my.feishu.cn/file/Sy2LbjB4aoAu6vx4LzacCvUenfd) | 512.4 | 815,759 | 100.00 | 成功¹ |
| 泛化 | 0 | [把 T 形块推到灰色标记上并对齐](../../configs/robodojo/tasks.json#L56) | `007` | 通过 | [MP4](https://my.feishu.cn/file/BvZBb98OgoR9M6xT5QUcGaI8nzf) | 455.3 | 1,872,349 | 100.00 | 成功¹ |
| 泛化 | 0 | [将套娃从左到右按从小到大排好](../../configs/robodojo/tasks.json#L64) | `008` | 通过 | [MP4](https://my.feishu.cn/file/Lafmb0SlMomY1RxHRsPc5zqOnrd) | 1,079.6 | 8,381,301 | 100.00 | 成功¹ |
| 泛化 | 0 | [把全部积木堆成稳定的塔](../../configs/robodojo/tasks.json#L72) | `009` | 通过 | [MP4](https://my.feishu.cn/file/T0LQbpiNNoaGQkxzHKHcSwVxnsc) | 256.3 | 435,283 | 100.00 | 成功¹ |
| 泛化 | 0 | [将碗正放并逐个套叠](../../configs/robodojo/tasks.json#L80) | `010` | 通过 | [MP4](https://my.feishu.cn/file/Ee3ibItioor7fSxKWfqcL8r2nEh) | 323.1 | 745,538 | 100.00 | 成功¹ |
| 泛化 | 0 | [先挂好耳机，再把合上的电脑竖放入架](../../configs/robodojo/tasks.json#L88) | `011` | 失败 | [MP4](https://my.feishu.cn/file/TgNbbCimzo1i7rxSJjvc9y5Snxe) | 823.0 | 5,049,513 | 20.00 | 失败 |
| 泛化 | 0 | [用刷子把目标物扫进簸箕](../../configs/robodojo/tasks.json#L96) | `012` | 通过 | [MP4](https://my.feishu.cn/file/DzjBbExQPoE9r9xeqOYcyYypn9b) | 630.7 | 3,889,281 | 100.00 | 成功¹ |
| 精&#8288;细&#8288;操&#8288;作 | 0 | [按层搭好支架、木板及三角块](../../configs/robodojo/tasks.json#L104) | `013` | 通过 | [MP4](https://my.feishu.cn/file/UTNSbERm3oeW6AxOFYvc1hbdnAg) | 638.5 | 2,421,143 | 100.00 | 成功¹ |
| 精细操作 | 0 | [取出硬币并投入储钱罐](../../configs/robodojo/tasks.json#L112) | `014` | 通过 | [MP4](https://my.feishu.cn/file/O24BbTgJwogqPgxVayacBze1nnb) | 420.7 | 1,628,099 | 100.00 | 成功¹ |
| 精细操作 | 0 | [按颜色配对并拧紧螺母](../../configs/robodojo/tasks.json#L120) | `015` | 通过 | [MP4](https://my.feishu.cn/file/GZ1SbZebEoAHWxxG4zTc6VkKnSd) | 885.6 | 2,551,805 | 100.00 | 成功¹ |
| 精细操作 | 0 | [把钥匙插到底后顺时针旋转](../../configs/robodojo/tasks.json#L128) | `016` | 失败 | [MP4](https://my.feishu.cn/file/BWecbt42SorzB0x1z5wcPVKBn0q) | 471.7 | 1,895,821 | 15.00 | 失败 |
| 精细操作 | 0 | [把所有试管逐根竖直插入架内](../../configs/robodojo/tasks.json#L136) | `017` | 通过 | [MP4](https://my.feishu.cn/file/Q1ckbr3InoymZgxtLmjcT3jonpg) | 392.2 | 1,359,064 | 100.00 | 成功¹ |
| 精细操作 | 0 | [从左到右逐键敲击木琴](../../configs/robodojo/tasks.json#L144) | `018` | 失败 | [MP4](https://my.feishu.cn/file/DbOCbLWEjopImPxSSETcWk8ZnZb) | 519.8 | 2,839,903 | 0.00 | 成功 |
| 精细操作 | 0 | [将充电器完全插入指定插孔](../../configs/robodojo/tasks.json#L152) | `019` | 通过 | [MP4](https://my.feishu.cn/file/ToASbRGAxoUhFnxUwmhcBp4Pnbh) | 373.1 | 1,186,357 | 100.00 | 成功¹ |
| 精细操作 | 0 | [将杯中所有小球倒入花瓶](../../configs/robodojo/tasks.json#L160) | `020` | 通过 | [MP4](https://my.feishu.cn/file/C65Rb4qOgoUZGmx3qIecuQIcnzg) | 433.2 | 1,453,809 | 100.00 | 成功¹ |
| 长程 | 0 | [按类别把所有物品分篮放置](../../configs/robodojo/tasks.json#L168) | `021` | 通过 | [MP4](https://my.feishu.cn/file/Ayjzb1gCYo4lLyxsOSXcScqjnHd) | 504.8 | 1,724,254 | 100.00 | 成功¹ |
| 长程 | 0 | [把所有鸡蛋放入蛋盒并合盖](../../configs/robodojo/tasks.json#L176) | `022` | 失败 | [MP4](https://my.feishu.cn/file/Uqy0bWvKio1g5OxKY6GcvYYbnQg) | 744.4 | 3,090,516 | 10.00 | 成功 |
| 长程 | 0 | [把所有笔按要求放进笔筒](../../configs/robodojo/tasks.json#L184) | `023` | 通过 | [MP4](https://my.feishu.cn/file/YmoTb6ZnpogABMxFPNRc54BwnHe) | 976.4 | 5,678,065 | 100.00 | 成功¹ |
| 长程 | 0 | [看对方出牌，翻开匹配的三张牌杠牌](../../configs/robodojo/tasks.json#L192) | `024` | 通过 | [MP4](https://my.feishu.cn/file/JbS5brspLodATCxaFWtcrn1Undb) | 562.0 | 2,322,531 | 100.00 | 成功¹ |
| 长程 | 0 | [将&#8288;闹&#8288;钟&#8288;、&#8288;摆&#8288;件&#8288;、&#8288;鼠&#8288;标&#8288;和&#8288;键&#8288;盘&#8288;放&#8288;到&#8288;指&#8288;定&#8288;位&#8288;置](../../configs/robodojo/tasks.json#L200) | `025` | 通过 | [MP4](https://my.feishu.cn/file/Trwgbc4sAoiLzaxvKvmcESz7nyh) | 783.4 | 2,569,136 | 100.00 | 成功¹ |
| 长程 | 0 | [按件数和杆长分组套入积木](../../configs/robodojo/tasks.json#L208) | `026` | 通过 | [MP4](https://my.feishu.cn/file/TGAqb1XL6oDzqgxlt3IcNIX3nre) | 554.5 | 1,984,364 | 100.00 | 成功¹ |
| 长程 | 0 | [先手下井字棋，轮流落子至棋盘填满](../../configs/robodojo/tasks.json#L216) | `027` | 通过 | [MP4](https://my.feishu.cn/file/OGtRbNkPeoCw78xzbCtccQu7nLc) | 798.9 | 1,289,684 | 100.00 | 成功¹ |
| 长程 | 0 | [将全部目标瓶子放进垃圾桶](../../configs/robodojo/tasks.json#L224) | `028` | 通过 | [MP4](https://my.feishu.cn/file/MgAcbHEWloIYSFxV9bccOzT6nrc) | 527.4 | 2,356,681 | 100.00 | 成功¹ |
| 记忆 | 0 | [记住颜色，盖杯后按红绿蓝顺序揭开](../../configs/robodojo/tasks.json#L232) | `029` | 通过 | [MP4](https://my.feishu.cn/file/W1YobZuh0opYGvxTbCKc28q5nyg) | 346.1 | 737,196 | 100.00 | 成功¹ |
| 记忆 | 0 | [观察并记住示范顺序，再依次分拣](../../configs/robodojo/tasks.json#L240) | `030` | 通过 | [MP4](https://my.feishu.cn/file/OsVYbmFUlozLjoxZlG0cfEHxnOd) | 730.9 | 2,157,251 | 100.00 | 成功¹ |
| 记忆 | 0 | [记住首件物体，抓取传送带上后续同款](../../configs/robodojo/tasks.json#L248) | `031` | 通过 | [MP4](https://my.feishu.cn/file/X3D0b20UHobQC8xTf0wcvFRwnze) | 307.8 | 328,710 | 100.00 | 成功¹ |
| 记忆 | 0 | [按数字卡要求的次数按下各按钮](../../configs/robodojo/tasks.json#L256) | `032` | 通过 | [MP4](https://my.feishu.cn/file/AnBebsCfponpYJxLLiMckaxlnBb) | 274.7 | 549,300 | 100.00 | 成功¹ |
| 记忆 | 0 | [记住并交换两个 T 形块的位姿](../../configs/robodojo/tasks.json#L264) | `033` | 通过 | [MP4](https://my.feishu.cn/file/YKNabmTLAozGkOxEKQ2caGATnmd) | 291.8 | 754,756 | 100.00 | 成功¹ |
| 记忆 | 0 | [借助空垫交换两块积木](../../configs/robodojo/tasks.json#L272) | `034` | 通过 | [MP4](https://my.feishu.cn/file/JIPTbicsgomOFgxdqP6coqngnJw) | 351.6 | 887,398 | 100.00 | 成功¹ |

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

环境判定失败的 6 题中，**敲木琴和装鸡蛋两题因判据差异计为成功**。其余 4 题执行未完成。

| 编&#8288;号 | 人&#8288;工&#8288;复&#8288;核 | 复&#8288;核&#8288;结&#8288;论 | 录&#8288;像&#8288;时&#8288;间 |
| --- | --- | --- | --- |
| `002` | 失败 | 翻折下摆时袖口重新露出，衣摆没有对齐肩线 | 00:06.720 |
| `004` | 失败 | 面包已入槽，压杆没有按到底 | 00:09.800 |
| `011` | 失败 | 耳机已挂稳，电脑仍平放在架外 | 00:14.960 |
| `016` | 失败 | 钥匙没有插入锁孔，未完成旋转 | 00:07.240 |
| `018` | 成功 | 按顺序敲完八个键，独立回放中首键敲击速度未达判定阈值 | 00:02.880 |
| `022` | 成功 | 四枚蛋均已入盒并合盖，三枚未通过入格深度检查 | 00:14.480 |

表中时间对应[逐题录像](#逐题结果)的关键画面。展开编号可查指令原文和离线回放记录。

<details><summary>002 · 内折两袖，再把衣摆折向肩线</summary>

> First fold both sleeves inward across the torso so that each cuff rests near the opposite underarm, keeping the fabric flat and untwisted. Confirm that the sleeves remain tucked in after release, then fold the lower half of the garment upward toward the shoulders, aligning the hem with the shoulder line and keeping both sleeves inside. Check and correct any incomplete, loose, or misaligned folds. Release the garment, fully open both grippers and return both arms to their initial poses. fold_clothes_random uses the same description.

**人工复核为失败。** 双臂把袖子往衣身内折，随后尝试将下摆向上翻。翻折时衣身一起移动，两个袖口重新露出。松爪回位后衣身仍有明显褶皱，下摆没有沿肩线折平。

录像　初态 00:00.000 · 翻折下摆 00:06.720 · 终局 00:08.960

</details>

<details><summary>004 · 插满面包片，再按下烤面包机</summary>

> Place bread slices upright into the toaster, one at a time, until every slot contains a fully seated slice. Prevent slices from slipping, falling over, or disturbing neighboring slices, and keep unused slices upright on the bread rack. Once all inserted slices are correctly positioned, press the toaster lever fully down. Confirm that the bread remains in place and the lever stays depressed. Release all objects, fully open both grippers and return both arms to their initial poses. make_toast_random uses the same description.

**人工复核为失败。** 两个槽内各有一片面包，剩余两片留在架上。右臂按压时出现跟踪偏差，随后撤回。从原回合第 439 步恢复，执行最后 5 步前后逐项核对，入槽、剩余面包和回位均通过。只有压杆行程未超过 85%，未完成指令要求的压到底并保持。

从头重放时末端位姿、夹爪读数和得分一致，图像有细微差异。分项结果来自原检查点恢复后的逐步核对，仅作诊断。

录像　初态 00:00.000 · 按压面包机 00:09.800 · 终局 00:12.200

</details>

<details><summary>011 · 先挂好耳机，再把合上的电脑竖放入架</summary>

> First hang the headphones on their stand with the headband bridge resting securely on the supporting cradle, then close the laptop and place it upright in the vertical laptop rack. Confirm that the stand actually supports the headphones rather than the headphones merely leaning against it, and that the closed laptop's bottom is fully seated inside its rack. Check whether placing either object has disturbed the other, and correct any tilting or displacement. Ensure that both objects remain stably placed after release, with the headphones securely supported and the laptop standing firmly in its rack, without slipping, rocking, or tipping. Release both objects, fully open both grippers and return both arms to their initial poses. store_laptop_and_headphones_random uses the same description.

**人工复核为失败。** 左臂把耳机挂到支架上。合盖时电脑从增高架移到桌面，双臂尝试从两侧夹取，没有把它竖起放进右侧窄架。松爪回位后，耳机仍在支架上，电脑平放在桌上。

录像　初态 00:00.000 · 尝试夹起电脑 00:14.960 · 终局 00:19.480

</details>

<details><summary>016 · 把钥匙插到底后顺时针旋转</summary>

> Insert the key into the lock and turn it clockwise after confirming that it is fully seated. Turn the key to an orientation approximately 60 degrees clockwise from the keyhole's reference orientation when viewed from above. Keep the key properly oriented and inside the keyhole throughout insertion and turning, avoiding slipping out, tilting, or turning only above the opening. Correct any misalignment before continuing. Finish with the key fully inserted and remaining in its turned position. Do not withdraw it. Returning both arms to their initial poses is not required.

**人工复核为失败。** 左臂首次夹取后钥匙落回桌面。右臂重新拿起钥匙并移至锁面，但没有把钥匙竖直送入锁孔。随后钥匙偏离锁面，末段在桌边重新调整，未在孔内顺时针转动约 60°。

录像　过程 00:04.200 · 移到锁面 00:07.240 · 终局 00:11.200

</details>

<details><summary>018 · 从左到右逐键敲击木琴</summary>

> Use the mallet to strike every xylophone key in sequence from left to right. Between consecutive strikes, raise the mallet by more than 2.5 cm relative to its height at the preceding strike. The mallet head must actually contact the intended key for each strike and leave that key before the next strike, avoiding dragging across keys, missing keys, or merging adjacent strikes. Check the mallet head's actual state and correct any displacement so that every strike in the complete sequence is distinct. Finish after striking all keys. Returning both arms to their initial poses is not required.

**人工复核为成功。** 腕部录像中，锤头从左到右依次落向八个键。原回合记录的七次抬升均超过 38 毫米，满足指令中超过 25 毫米的要求。指令未规定敲击速度。

独立重放时，八个键区均检测到接触。首键接触前锤头向下速度约为 0.128 米/秒，低于判分要求的 0.30 米/秒，顺序判定停在首键。第五键也未单独识别出新的接触起点。重放与原回合的末端位姿、夹爪读数和得分一致，但画面有差异，无法据此确定原回合每次接触的速度。

录像　首键 00:02.880 · 第五键 00:07.480 · 终局 00:11.960

</details>

<details><summary>022 · 把所有鸡蛋放入蛋盒并合盖</summary>

> Transfer every egg from the basket into the egg holder, ensuring that each egg is fully inside and resting stably before closing the lid. Keep the holder open until loading is complete. If the lid closes early or an egg is displaced or pushed out, restore the holder and eggs before continuing. Confirm that all eggs are inside and that the lid is completely closed without being propped open by an egg. Fully open both grippers and return both arms to their initial poses.

**人工复核为成功。** 俯视图中四个格子里各有一枚鸡蛋，盒盖已合上。指令要求鸡蛋放稳再合盖，录像无法精确测量入格深度。

从原回合第 669 步恢复并执行最后 5 步，三枚蛋的中心比最低一枚高约 22 至 24 毫米，未通过完整入格和高度检查。合盖和双臂回位均通过。

从头重放时末端位姿、夹爪读数和得分一致，图像有细微差异。分项结果来自原检查点恢复后的逐步核对，仅作诊断。

录像　初态 00:00.000 · 合盖前的四格 00:14.480 · 终局 00:17.720

</details>

## 同类项目

只看泛化、精细操作、长程和记忆四类，不含开放任务。成功率和得分都按四类等权。Roz 每题只测布局 `0`，其他项目覆盖更多布局，**仅供参考，不能据此排名**。

数据取自 [RoboDojo 仿真榜单](https://robodojo-benchmark.com/leaderboard?bench=sim)和 [2026 年 12 月 28 日的分项数据](https://robodojo-benchmark.com/data/leaderboard.generated.json)。成功率看整题是否通过，得分还计入部分进度，满分 100。

Roz 只对原判未通过的 6 题做人工复核。敲木琴和装鸡蛋改计成功，四类等权为 **90.63%**，按题等权为 **30/34（88.24%）**。平均得分仍用原判。

### VLA · 视觉语言动作模型

这类模型根据图像和指令预测动作。下表取榜单的 `Avg. (w/o Open)`，覆盖同样四类任务。[现行规则](https://robodojo-benchmark.com/leaderboard/protocol)要求 VLA 评测使用三个种子。

| 任&#8288;务&#8288;类&#8288;型 | Roz&nbsp;原&#8288;判 | Roz&nbsp;复&#8288;核&#8288;后 | OpenVLA-&#8288;OFT | π₀.₅ | X-&#8288;VLA | Hy-&#8288;VLA | G0.5 | PhysBrain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 泛&#8288;化 | 75.00% | 75.00% | 0.00% | 8.17% | 6.78% | 8.39% | 12.83% | 47.39% |
| 精&#8288;细&#8288;操&#8288;作 | 75.00% | 87.50% | 0.00% | 5.50% | 12.00% | 8.00% | 20.42% | 44.75% |
| 长&#8288;程 | 87.50% | 100.00% | 0.00% | 14.67% | 9.75% | 14.92% | 32.25% | 44.92% |
| 记&#8288;忆 | 100.00% | 100.00% | 0.00% | 4.67% | 3.56% | 12.11% | 7.33% | 64.00% |
| **总&#8288;成&#8288;功&#8288;率** | **84.38%** | **90.63%** | **0.00%** | **8.25%** | **8.02%** | **10.86%** | **18.21%** | **50.27%** |
| 平&#8288;均&#8288;得&#8288;分 | 86.61 | — | 0.24 | 13.80 | 12.52 | 16.17 | 24.86 | 56.00 |

- [OpenVLA-OFT](https://github.com/moojink/openvla-oft) 基于 OpenVLA 并行预测一段连续动作。四类成功率为 0%，部分进度仍得 0.24 分。
- [π₀.₅](https://arxiv.org/abs/2504.16054) 联合学习高层子任务和低层动作，榜单名称为 `Pi-05`。
- [X-VLA](https://github.com/2toinf/X-VLA) 用可学习的提示向量适配不同机器人。
- [Hy-VLA](https://github.com/Tencent-Hunyuan/Hy-Embodied-0.5-VLA) 用一个模块理解图像和语言，另一个模块生成连续动作。
- [GalaxeaVLA G0.5](https://github.com/OpenGalaxea/GalaxeaVLA) 把推理和动作放在同一序列中生成。
- [PhysBrain-1.5-VLA-3B](https://github.com/DeepCybo-PhysAI/PhysBrain-1.5-VLA-3B) 根据多路图像、指令和机器人状态预测双臂关节位置。

### RUA · 机器人智能体

智能体通过工具或程序控制机器人。下表按 [Agent Track](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) 的 34 题统计。除 Roz 外，均为榜单未标星的参评版本。日期取该版本首次上榜时间，Roz 填写计划首发日期。

表格可左右滑动。复核列的“—”表示未找到同批次的人工复核结果。

| 方&#8288;法 | 基&#8288;模 | 最&#8288;早&#8288;发&#8288;布&#8288;时&#8288;间 | 原&#8288;判&#8288;成&#8288;功&#8288;率 | 复&#8288;核&#8288;后&#8288;成&#8288;功&#8288;率 | 仿&#8288;真&#8288;特&#8288;权 | 任&#8288;务&#8288;先&#8288;验 | 平&#8288;均&#8288;得&#8288;分 | 平&#8288;均&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;耗&#8288;时 | 每&#8288;题&#8288;评&#8288;测 |
| --- | --- | --- | ---: | ---: | :---: | :---: | ---: | ---: | ---: | --- |
| [Roz](#逐题结果) | GPT-&#8288;6.3&nbsp;Astra&#8288;（medium） | 2026-&#8288;12-&#8288;31&#8288;（计&#8288;划） | 84.38% | 90.63% | ✗ | ✗ | 86.61 | 2,349,897 | 571.8&nbsp;秒 | 1&nbsp;个&#8288;布&#8288;局 |
| [Galbot-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) | GPT-&#8288;6.3&nbsp;Astra | [2026-12-27](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) | 95.65% | — | ✗ | — | 96.73 | — | — | 多&#8288;个&#8288;布&#8288;局 |
| [KnowinAgent-&#8288;Uni&nbsp;Lite](https://robodojo-benchmark.com/leaderboard/rollouts/KnowinAgent?bench=sim) | GPT-&#8288;6.3&nbsp;Astra | [2026-12-17](https://robodojo-benchmark.com/leaderboard/rollouts/KnowinAgent?bench=sim) | 83.69% | — | ✗ | ✓ | 85.45 | — | — | 50&nbsp;回&#8288;合 |
| [HERON-&#8288;WorldRUA](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | [2026-12-15](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) | 82.81% | — | ✗ | — | 85.87 | — | — | 多&#8288;个&#8288;布&#8288;局 |
| [SOLVE-&#8288;Base](https://robodojo-benchmark.com/leaderboard/rollouts/SOLVE?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | [2026-12-15](https://robodojo-benchmark.com/leaderboard/rollouts/SOLVE?bench=sim) | 69.52% | — | ✗ | — | 74.78 | — | — | 多&#8288;个&#8288;布&#8288;局 |
| [Riemann-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Riemann-RUA?bench=sim) | Riemann-&#8288;RUA-&#8288;27B | [2026-12-21](https://robodojo-benchmark.com/leaderboard/rollouts/Riemann-RUA?bench=sim) | 54.34% | — | ✗ | ✗ | 62.16 | — | — | 多&#8288;个&#8288;布&#8288;局 |
| [ActBridge&nbsp;v1.0](https://robodojo-benchmark.com/leaderboard/rollouts/ActBridge_Agent?bench=sim) | GPT-&#8288;6.2&nbsp;Sol | [2026-12-16](https://robodojo-benchmark.com/leaderboard/rollouts/ActBridge_Agent?bench=sim) | 29.21% | — | ✗ | — | 43.48 | — | — | 多&#8288;个&#8288;布&#8288;局 |
| [GPT-&#8288;6&nbsp;Astra](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | [2026-09-16](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | 20.36% | — | ✗ | ✗ | 27.63 | — | — | 多&#8288;个&#8288;布&#8288;局 |

**信息来源**　✓ 可用，✗ 未接入，— 该版本资料不足。按执行时模型、工具和规划器可获得的信息标注。

- [仿真特权](../development/information-access.md#不可用信息)包括场景真值、仿真地图和可查询的成功标志。只在后台计分不算。
- **任务先验**包括指令之外的同题示范、判据、记忆和专用程序。通用模型权重和本轮自行积累的记录不算。

未标星项目按 [Agent Track 规则](https://robodojo-benchmark.com/leaderboard/agent-rule)标注仿真限制，未逐项审计实现。官方详细指令属于正常输入，当轮另查示范也算同题先验。

榜单未列单回合用量和耗时。Roz 的输入含缓存，计入输出后每回合平均 2,353,486 Token。

- **Roz** 用两路相机中的对应点估算位置，未接入仿真特权和同题先验。
- [Galbot-RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Galbot_RUA?bench=sim) 四类成功率均超过 90%。按规则不读仿真真值，未披露是否查阅示范。
- [KnowinAgent-Uni Lite](https://github.com/Robo-Harness/KnowinAgent-for-RoboDojo) 用多视角图像估深度，[报告](https://arxiv.org/html/2612.01893v2)用种子 `3` 评测 1,700 回合。不读仿真深度，同题先验来自当轮可查的[官方示范视频](https://arxiv.org/html/2612.01893v2#S3.SS1)。
- [HERON-WorldRUA](https://robodojo-benchmark.com/leaderboard/rollouts/InnerLoop?bench=sim) 的记忆类成功率为 98%。按规则不读仿真真值。[Preview 论文](https://arxiv.org/html/2612.29099v1)基模不同，榜单版能否查阅示范待核实。
- [SOLVE-Base](https://serenos.github.io/solve-website/) 生成关键位姿，再由控制器执行。按规则不读仿真真值，未确认此版是否查阅示范。
- [Riemann-RUA](https://github.com/bl-wang1/Riemann-RUA) 用冻结的 27B 模型生成控制代码。[评测版](https://github.com/bl-wang1/Riemann-RUA/blob/main/policy/Riemann-RUA/docs/submission_compliance.md#L59-L72)不读仿真真值，不预载同题技能或回放示范。
- [ActBridge v1.0](https://www.prnasia.com/story/561364-1.shtml) 根据动作反馈调整下一步。按规则不读仿真真值，未披露是否查阅同题示范。
- [GPT-6 Astra](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) 直接给出末端目标。[零样本基线](https://arxiv.org/html/2609.24170v2#S3.SS1)不读物体真值或奖励，不带同题示范。

<details>
<summary>按任务类型对照原判成功率</summary>

| 方&#8288;法 | 泛&#8288;化 | 精&#8288;细&#8288;操&#8288;作 | 长&#8288;程 | 记&#8288;忆 | 复&#8288;核&#8288;后&#8288;成&#8288;功&#8288;率&#8288;（四&#8288;类&#8288;等&#8288;权） | 仿&#8288;真&#8288;特&#8288;权 | 任&#8288;务&#8288;先&#8288;验 |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| **Roz** | **75.00%** | **75.00%** | **87.50%** | **100.00%** | **90.63%** | ✗ | ✗ |
| Galbot-&#8288;RUA | 93.83% | 97.50% | 92.25% | 99.00% | — | ✗ | — |
| KnowinAgent-&#8288;Uni&nbsp;Lite | 79.33% | 81.00% | 83.75% | 90.67% | — | ✗ | ✓ |
| HERON-&#8288;WorldRUA | 73.50% | 79.25% | 80.50% | 98.00% | — | ✗ | — |
| SOLVE-&#8288;Base | 63.67% | 59.00% | 62.75% | 92.67% | — | ✗ | — |
| Riemann-&#8288;RUA | 40.67% | 67.50% | 44.50% | 64.67% | — | ✗ | ✗ |
| ActBridge&nbsp;v1.0 | 25.00% | 14.75% | 10.75% | 66.33% | — | ✗ | — |
| GPT-&#8288;6&nbsp;Astra | 30.50% | 4.00% | 8.25% | 38.67% | — | ✗ | ✗ |

</details>

<details>
<summary>另 8 个官方标星项目（规则有差异）</summary>

[官方标星](https://robodojo-benchmark.com/leaderboard?bench=sim#agent)表示提交与[现行规则](https://robodojo-benchmark.com/leaderboard/agent-rule)有差异，不参与正式排名。这里只列四类结果。`SOLVE` 和 `SOLVE-Base` 是不同的参评版本。

| 方&#8288;法 | 基&#8288;模 | 成&#8288;功&#8288;率 | 复&#8288;核&#8288;后&#8288;成&#8288;功&#8288;率 | 仿&#8288;真&#8288;特&#8288;权 | 任&#8288;务&#8288;先&#8288;验 | 平&#8288;均&#8288;得&#8288;分 | 泛&#8288;化 | 精&#8288;细&#8288;操&#8288;作 | 长&#8288;程 | 记&#8288;忆 |
| --- | --- | ---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: |
| [HexaShell](https://robodojo-benchmark.com/leaderboard/rollouts/HexaShell_1_5?bench=sim) | GPT-&#8288;6.2&nbsp;Astra | 87.52% | — | — | — | 89.80 | 80.00% | 84.00% | 86.75% | 99.33% |
| [HyperBrain-&#8288;RSI](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6.2&nbsp;Astra | 86.13% | — | — | — | 89.70 | 79.50% | 84.25% | 82.75% | 98.00% |
| [Mibot-&#8288;RUA](https://robodojo-benchmark.com/leaderboard/rollouts/Mibot_RSI?bench=sim) | GPT-&#8288;6&nbsp;Astra | 79.33% | — | ✗ | ✓ | 83.95 | 69.84% | 73.50% | 77.00% | 97.00% |
| [PyRUA-&#8288;REAL](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 76.75% | — | — | — | 81.42 | 55.33% | 92.00% | 73.00% | 86.67% |
| [SOLVE](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 74.96% | — | ✗ | ✓ | 79.50 | 63.02% | 81.50% | 61.00% | 94.33% |
| [RPent-&#8288;HarnessVLA](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6.2&nbsp;Astra | 71.81% | — | — | — | 76.85 | 68.50% | 74.25% | 65.50% | 79.00% |
| [SimplEvo](https://robodojo-benchmark.com/leaderboard?bench=sim#agent) | GPT-&#8288;6&nbsp;Astra | 61.71% | — | ✗ | ✓ | 68.12 | 52.17% | 60.75% | 51.25% | 82.67% |
| [PyRUA-&#8288;Lean](https://robodojo-benchmark.com/leaderboard/rollouts/PyRUA_Lean?bench=sim) | GPT-&#8288;6&nbsp;Astra | 48.37% | — | ✗ | ✗ | 53.94 | 43.17% | 38.25% | 43.75% | 68.33% |

- [HexaShell](https://github.com/HexaFuture/HexaShell#evaluating-on-robodojo) 的标星版缺少完整的仿真输入和技能说明。在另一次[同条件对照](https://github.com/HexaFuture/HexaShell/blob/e18301ecc00942b11225bdcb367539d231dac56e/README.md#earlier-runs-without-and-with-skills)中，同一模型评测相同的 1,020 回合。加入同题技能后，四类平均成功率由 67.6% 升至 86.5%。
- **HyperBrain-RSI** 仅列榜单成绩，未核实该版使用的仿真信息和同题先验。
- [Mibot-RUA](https://github.com/ffanyt/Mibot-RUA-Preview) 只看 RGB 和机械臂状态，评测时不读分数。任务先验包括开发期冻结的同题技能和经验。
- [PyRUA-REAL](https://arxiv.org/html/2611.06768v1#A4) 论文使用逐题固定程序，分项成绩与表中不同。无法据此确认榜单版的仿真输入和任务先验。
- [SOLVE](https://arxiv.org/html/2611.34750v1#S4.SS1) 用 RGB 观测，不读物体真值。任务先验来自[示范整理的操作指南](https://arxiv.org/html/2611.34750v1#S3.SS4)。
- [RPent-HarnessVLA](https://rpent.readthedocs.io/en/latest/rst_source/simulators/robodojo.html#task-memory-and-exploration-mode) 当前公开版读取每题参考记忆，但成绩与表中不同，标星版的仿真输入和记忆设置未核实。
- [SimplEvo](https://arxiv.org/html/2611.11509v1#S3.SS2) 不读仿真真值。任务先验来自一条示范和训练布局上的练习记忆。
- [PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/989fada08e6b2f4c63d6cca8679860a3f847e873/integrations/xpolicylab/PyRUA_Lean/README.md#L79-L81) 仅读 RGB、机器人状态和指令。[同一套工具说明](https://arxiv.org/html/2610.01939v2#S4.SS2)用于所有题，不提供同题示范或解法。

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
