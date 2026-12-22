# RoboDojo 双臂操作实验 · 34 题

**30 / 34 成功（88.24%），逐题平均 90.00 分。** 2026 年 12 月 21–22 日，Roz 在 ARX X5 双臂仿真中完成本地 Agent Track 开发评测。保留全部四道未成功任务，逐题采用原生评测器判定。

[离线回放](index.html) · [成绩 CSV](results.csv) · [统计、动作时间轴和证据摘要 JSON](results.json) · [文件校验清单](SHA256SUMS)

下载或复制整个文件夹，在本地 Chrome 中双击 `index.html`。不依赖服务器、模型、GPU 或原始数据盘。代码托管网站可能只展示 HTML 源码，单独保存 HTML 会缺少播放器脚本和视频。可以在页面地址后加 `#25` 直达整理桌面。

## 成绩与口径

| 类别 | 原生成功数 | 成功率 | 平均得分 |
|---|---:|---:|---:|
| 泛化 | 10 / 12 | 83.33% | 88.33 |
| 精细操作 | 7 / 8 | 87.50% | 87.50 |
| 长时程 | 7 / 8 | 87.50% | 87.50 |
| 记忆 | 6 / 6 | 100.00% | 100.00 |
| 逐题平均 | 30 / 34 | 88.24% | 90.00 |
| 四类等权 | — | 89.58% | 90.83 |

原生成功率按是否完成全部判定条件计算。得分保留部分进度，第 11 题收纳电脑和耳机获得 60 分，仍算未成功。逐题平均给每题相同权重。四类等权先计算每类平均，再对四类取平均，采用 [Agent 榜的聚合方式](https://robodojo-benchmark.com/leaderboard#agent)，排除 Open 类别。表中每题只有一个有效回合，不能据此给出官方排名或跨布局成功率。

34 个有效回合累计 **20,722 步、2,272 次模型请求、107,081,275 Token、6 小时 37 分 45 秒**。按逐请求 Token 用量区分缓存与长上下文，模型等效费用合计 **65.38 美元**。耗时含各题环境和策略启动及结果核验，未计入批间等待、开发、服务探针和中断回合。金额为费率快照估算，实际账单可能不同。

## 实验设置

- GPT-6.3 Astra，推理强度 medium。每题独立会话，按固定目录读入本题指令，每次最多执行 20 个关节控制步。提供头部和双腕 RGB、机器人本体状态、动作反馈及基于相机标定的几何计算，使用 X5 夹持中心作为模型端坐标。单会话 1,800 秒，最多 250 次工具调用。
- [RoboDojo d419d61](https://github.com/RoboDojo-Benchmark/RoboDojo/tree/d419d611ff7c5541be986c43e63420fa70e792c8) 和 [XPolicyLab e17e8b0](https://github.com/XPolicyLab/XPolicyLab/tree/e17e8b0934d193374a1aa16d90c9f0c64ca46d2e)。Isaac Sim 6 兼容副本，seed 0，layout 0。衣物使用表面可变形体，倒水使用兼容流体接口，未证实与 5.1 物理等价。
- 第 1–10 题取优化后的整批复测 joint2，第 11–20 题取 batch2。第 21–24、26–27 题取 batch3。第 28–34 题取 batch4。第 25 题取 retry25。第 25 题前两次、第 28 题首次因服务或通信异常中断，原记录单独保存，均未计入有效结果。早期控制器开发和离线回放分数也未混入。
- 开发时利用本地失败回合调整过操作提示和执行工具。没有完成[官方多布局评测](https://arxiv.org/html/2607.04434v1)与隐藏验证。根据[官方协议](https://robodojo-benchmark.com/leaderboard/protocol?lang=en#agent-track-rules)，该结果仅作为本地研发对照，不作官方合规成绩声明。

## 视频与复核

三视角各 2,313 帧，共 102 个原始 MP4。第一帧为初始观测，之后每个实际执行过的动作段对应一帧，零执行的规划拒绝不占视频帧。页面下方显示该段目标和累计步数，目标文字不代表操作已达成。原片按 25 帧/秒编码，回放默认四分之一速。直接点击画面可切换主视角，下方的动作列表可以定位观测帧。

`results.json` 包含逐题来源、指令摘要、模型策略代码摘要、原生结果及执行日志的 SHA-256。离线包不含账号、模型会话或完整运行目录。可在此目录运行 `sha256sum -c SHA256SUMS` 校验全部文件。

## 逐题结果与原片

| 序号 | 任务 | 判定 | 分数 | 步数 | 耗时（秒） | 估算美元 | 三视角 |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | [数字降序排列](index.html#1) | 成功 | 100 | 384 | 418 | 1.40 | [头部](media/01-arrange_largest_number-head.mp4) · [左腕](media/01-arrange_largest_number-left_wrist.mp4) · [右腕](media/01-arrange_largest_number-right_wrist.mp4) |
| 2 | [折叠衣服](index.html#2) | 未成功 | 0 | 500 | 518 | 1.40 | [头部](media/02-fold_clothes-head.mp4) · [左腕](media/02-fold_clothes-left_wrist.mp4) · [右腕](media/02-fold_clothes-right_wrist.mp4) |
| 3 | [悬挂马克杯](index.html#3) | 成功 | 100 | 518 | 651 | 2.57 | [头部](media/03-hang_mugs-head.mp4) · [左腕](media/03-hang_mugs-left_wrist.mp4) · [右腕](media/03-hang_mugs-right_wrist.mp4) |
| 4 | [烤吐司](index.html#4) | 成功 | 100 | 596 | 843 | 3.46 | [头部](media/04-make_toast-head.mp4) · [左腕](media/04-make_toast-left_wrist.mp4) · [右腕](media/04-make_toast-right_wrist.mp4) |
| 5 | [物品装箱](index.html#5) | 成功 | 100 | 1051 | 957 | 3.72 | [头部](media/05-pack_objects_into_box-head.mp4) · [左腕](media/05-pack_objects_into_box-left_wrist.mp4) · [右腕](media/05-pack_objects_into_box-right_wrist.mp4) |
| 6 | [倒水入杯](index.html#6) | 成功 | 100 | 337 | 545 | 1.22 | [头部](media/06-pour_liquid_into_cup-head.mp4) · [左腕](media/06-pour_liquid_into_cup-left_wrist.mp4) · [右腕](media/06-pour_liquid_into_cup-right_wrist.mp4) |
| 7 | [推动T形块](index.html#7) | 成功 | 100 | 471 | 586 | 2.27 | [头部](media/07-push_T-head.mp4) · [左腕](media/07-push_T-left_wrist.mp4) · [右腕](media/07-push_T-right_wrist.mp4) |
| 8 | [套娃按大小排序](index.html#8) | 成功 | 100 | 575 | 610 | 2.37 | [头部](media/08-sort_nesting_dolls_by_size-head.mp4) · [左腕](media/08-sort_nesting_dolls_by_size-left_wrist.mp4) · [右腕](media/08-sort_nesting_dolls_by_size-right_wrist.mp4) |
| 9 | [堆积木](index.html#9) | 成功 | 100 | 234 | 276 | 0.89 | [头部](media/09-stack_blocks-head.mp4) · [左腕](media/09-stack_blocks-left_wrist.mp4) · [右腕](media/09-stack_blocks-right_wrist.mp4) |
| 10 | [叠碗](index.html#10) | 成功 | 100 | 476 | 479 | 1.82 | [头部](media/10-stack_bowls-head.mp4) · [左腕](media/10-stack_bowls-left_wrist.mp4) · [右腕](media/10-stack_bowls-right_wrist.mp4) |
| 11 | [收纳电脑和耳机](index.html#11) | 未成功 | 60 | 749 | 1043 | 4.45 | [头部](media/11-store_laptop_and_headphones-head.mp4) · [左腕](media/11-store_laptop_and_headphones-left_wrist.mp4) · [右腕](media/11-store_laptop_and_headphones-right_wrist.mp4) |
| 12 | [清扫积木](index.html#12) | 成功 | 100 | 539 | 782 | 2.93 | [头部](media/12-sweep_blocks-head.mp4) · [左腕](media/12-sweep_blocks-left_wrist.mp4) · [右腕](media/12-sweep_blocks-right_wrist.mp4) |
| 13 | [搭建高塔](index.html#13) | 成功 | 100 | 750 | 898 | 2.68 | [头部](media/13-build_tower-head.mp4) · [左腕](media/13-build_tower-left_wrist.mp4) · [右腕](media/13-build_tower-right_wrist.mp4) |
| 14 | [投放硬币](index.html#14) | 成功 | 100 | 173 | 640 | 0.79 | [头部](media/14-deposit_coin-head.mp4) · [左腕](media/14-deposit_coin-left_wrist.mp4) · [右腕](media/14-deposit_coin-right_wrist.mp4) |
| 15 | [拧螺丝](index.html#15) | 成功 | 100 | 1863 | 1001 | 2.09 | [头部](media/15-fasten_screws-head.mp4) · [左腕](media/15-fasten_screws-left_wrist.mp4) · [右腕](media/15-fasten_screws-right_wrist.mp4) |
| 16 | [插入钥匙](index.html#16) | 成功 | 100 | 258 | 548 | 1.42 | [头部](media/16-insert_key-head.mp4) · [左腕](media/16-insert_key-left_wrist.mp4) · [右腕](media/16-insert_key-right_wrist.mp4) |
| 17 | [插入管子](index.html#17) | 成功 | 100 | 413 | 499 | 1.53 | [头部](media/17-insert_tubes-head.mp4) · [左腕](media/17-insert_tubes-left_wrist.mp4) · [右腕](media/17-insert_tubes-right_wrist.mp4) |
| 18 | [演奏木琴](index.html#18) | 未成功 | 0 | 283 | 655 | 2.03 | [头部](media/18-play_Xylophone-head.mp4) · [左腕](media/18-play_Xylophone-left_wrist.mp4) · [右腕](media/18-play_Xylophone-right_wrist.mp4) |
| 19 | [插入充电器](index.html#19) | 成功 | 100 | 274 | 461 | 1.45 | [头部](media/19-plug_in_charger-head.mp4) · [左腕](media/19-plug_in_charger-left_wrist.mp4) · [右腕](media/19-plug_in_charger-right_wrist.mp4) |
| 20 | [小球倒入花瓶](index.html#20) | 成功 | 100 | 373 | 551 | 1.35 | [头部](media/20-pour_balls_into_vase-head.mp4) · [左腕](media/20-pour_balls_into_vase-left_wrist.mp4) · [右腕](media/20-pour_balls_into_vase-right_wrist.mp4) |
| 21 | [物品分类](index.html#21) | 成功 | 100 | 796 | 1086 | 2.30 | [头部](media/21-classify_objects-head.mp4) · [左腕](media/21-classify_objects-left_wrist.mp4) · [右腕](media/21-classify_objects-right_wrist.mp4) |
| 22 | [摆放鸡蛋](index.html#22) | 未成功 | 0 | 675 | 683 | 1.55 | [头部](media/22-fill_egg_holder-head.mp4) · [左腕](media/22-fill_egg_holder-left_wrist.mp4) · [右腕](media/22-fill_egg_holder-right_wrist.mp4) |
| 23 | [填装笔筒](index.html#23) | 成功 | 100 | 1063 | 738 | 2.32 | [头部](media/23-fill_pen_holder-head.mp4) · [左腕](media/23-fill_pen_holder-left_wrist.mp4) · [右腕](media/23-fill_pen_holder-right_wrist.mp4) |
| 24 | [麻将开杠](index.html#24) | 成功 | 100 | 553 | 627 | 1.63 | [头部](media/24-make_kong-head.mp4) · [左腕](media/24-make_kong-left_wrist.mp4) · [右腕](media/24-make_kong-right_wrist.mp4) |
| 25 | [整理桌面](index.html#25) | 成功 | 100 | 889 | 1300 | 4.57 | [头部](media/25-organize_table-head.mp4) · [左腕](media/25-organize_table-left_wrist.mp4) · [右腕](media/25-organize_table-right_wrist.mp4) |
| 26 | [堆叠玩具](index.html#26) | 成功 | 100 | 888 | 786 | 1.90 | [头部](media/26-play_stacking_toy-head.mp4) · [左腕](media/26-play_stacking_toy-left_wrist.mp4) · [右腕](media/26-play_stacking_toy-right_wrist.mp4) |
| 27 | [井字棋](index.html#27) | 成功 | 100 | 1081 | 969 | 0.80 | [头部](media/27-play_tic_tac_toe-head.mp4) · [左腕](media/27-play_tic_tac_toe-left_wrist.mp4) · [右腕](media/27-play_tic_tac_toe-right_wrist.mp4) |
| 28 | [瓶子放入垃圾桶](index.html#28) | 成功 | 100 | 645 | 668 | 1.77 | [头部](media/28-put_bottles_into_dustbin-head.mp4) · [左腕](media/28-put_bottles_into_dustbin-left_wrist.mp4) · [右腕](media/28-put_bottles_into_dustbin-right_wrist.mp4) |
| 29 | [遮盖积木](index.html#29) | 成功 | 100 | 427 | 396 | 0.77 | [头部](media/29-cover_blocks-head.mp4) · [左腕](media/29-cover_blocks-left_wrist.mp4) · [右腕](media/29-cover_blocks-right_wrist.mp4) |
| 30 | [模仿排序顺序](index.html#30) | 成功 | 100 | 1320 | 1117 | 1.77 | [头部](media/30-imitate_sorting_sequence-head.mp4) · [左腕](media/30-imitate_sorting_sequence-left_wrist.mp4) · [右腕](media/30-imitate_sorting_sequence-right_wrist.mp4) |
| 31 | [传送带匹配抓取](index.html#31) | 成功 | 100 | 460 | 545 | 0.89 | [头部](media/31-match_and_pick_from_conveyor-head.mp4) · [左腕](media/31-match_and_pick_from_conveyor-left_wrist.mp4) · [右腕](media/31-match_and_pick_from_conveyor-right_wrist.mp4) |
| 32 | [按数字操作](index.html#32) | 成功 | 100 | 297 | 449 | 0.68 | [头部](media/32-press_by_number-head.mp4) · [左腕](media/32-press_by_number-left_wrist.mp4) · [右腕](media/32-press_by_number-right_wrist.mp4) |
| 33 | [交换T形块](index.html#33) | 成功 | 100 | 380 | 719 | 1.11 | [头部](media/33-swap_T-head.mp4) · [左腕](media/33-swap_T-left_wrist.mp4) · [右腕](media/33-swap_T-right_wrist.mp4) |
| 34 | [交换积木](index.html#34) | 成功 | 100 | 431 | 822 | 1.51 | [头部](media/34-swap_blocks-head.mp4) · [左腕](media/34-swap_blocks-left_wrist.mp4) · [右腕](media/34-swap_blocks-right_wrist.mp4) |
