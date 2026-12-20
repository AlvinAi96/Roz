# RoboTwin 2.0 Clean · 50 题实验记录

**40/50 通过（80%）** · 10 题失败 · 0 题未判定。2026-12-19 至 20 日，每题使用一个有效初态，覆盖公开 50 题。该结果不能外推为每题 100 次的榜单分数。

[运行与复现](dual-arm.md) · [逐题成绩](#逐题成绩) · [原始用量和哈希](../artifacts/acceptance/robotwin-clean-50/results.json) · [视频与前端索引](https://github.com/AlvinAi96/Roz/tree/media/robotwin-clean-50) · [历史结果](history/robotwin/README.md)

| 03 · 双瓶抓取 | 08 · 积木交接 | 17 · 大小排序 |
|:---:|:---:|:---:|
| ![03-pick_dual_bottles](../artifacts/acceptance/robotwin-clean-50/previews/03-pick_dual_bottles.jpg) | ![08-handover_block](../artifacts/acceptance/robotwin-clean-50/previews/08-handover_block.jpg) | ![17-blocks_ranking_size](../artifacts/acceptance/robotwin-clean-50/previews/17-blocks_ranking_size.jpg) |

以上为离线回放机位的画面。在线策略只使用头部相机。

## 分批成绩

| 题号 | 原&#8288;生&#8288;成&#8288;功&#8288;率 | 平&#8288;均&#8288;耗&#8288;时 | 平&#8288;均&nbsp;Token | 平&#8288;均&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;非&#8288;缓&#8288;存&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;输&#8288;出&nbsp;Token | 估&#8288;价&#8288;/&#8288;题 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01–10 | 90% | 165.33&nbsp;s | 668,960 | 635,772 | 31,982 | 1,205 | $0.56 |
| 11–20 | 80% | 159.71&nbsp;s | 884,115 | 841,849 | 40,928 | 1,338 | $0.72 |
| 21–30 | 80% | 106.74&nbsp;s | 457,596 | 423,728 | 32,921 | 948 | $0.47 |
| 31–40 | 70% | 108.31&nbsp;s | 382,472 | 354,249 | 27,310 | 913 | $0.40 |
| 41–50 | 80% | 121.17&nbsp;s | 369,748 | 347,014 | 21,565 | 1,169 | $0.36 |
| 总体 | 80% | 132.26&nbsp;s | 552,578 | 520,522 | 30,941 | 1,115 | $0.50 |

50 题合计 27,628,917 Token。沿用 [LIBERO-PRO 的价格假设](../README.md#libero-pro-40-题)，按每百万 Token 缓存输入 $0.40、非缓存输入 $8、输出 $40 估算，共 **$25.02**。各列独立取整。最多四题并行，耗时是各回合独立计时，含初始化、模型等待和执行，不含离线回放或视频编码。

## 按任务类型

沿用[任务清单](robotwin-tasks.md)的人工分组。前四组的原句明确要求双臂配合。

| 操作类型 | 原生通过 | 平均耗时 | 平均 Token |
|---|---:|---:|---:|
| 两臂共同操作同一物体 | 2/2（100%） | 89.07 秒 | 226,144 |
| 两臂各操作一件物体 | 4/5（80%） | 181.43 秒 | 638,359 |
| 左右手直接交接 | 2/2（100%） | 181.57 秒 | 1,116,429 |
| 双臂分工与接续 | 4/6（66.7%） | 168.57 秒 | 980,957 |
| 排序与堆叠 | 6/6（100%） | 159.46 秒 | 680,323 |
| 按压与开合 | 6/6（100%） | 78.72 秒 | 377,946 |
| 姿态、工具与动态操作 | 4/7（57.1%） | 116.58 秒 | 471,621 |
| 抓取、放置与相对位置 | 12/16（75%） | 119.24 秒 | 388,455 |

## 版本与中断

- [Roz e8922fd](https://github.com/AlvinAi96/Roz/commit/e8922fdfefcd1dc521861986a5b2515efd7366ed) · [RoboTwin 1170211](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5) · demo_clean · Aloha-AgileX · GPT-6.3 Astra medium · SAM 3（0.35）。每题上限为 32 次工具调用、480 秒在线时间与原生动作步数上限。
- 保留第 1–24 题的原始回执。第 25–27 题首次因模型服务中断，工具调用与动作均为零，修复后从初态启动。中断尝试不计入均值。其余任务从头执行，未从检查点恢复，未按成绩换种子。
- 固定 seed 2 的原始结果为 40 PASS、9 FAIL、1 UNKNOWN。第 30 题增加了[初始化顺延](../src/roz_dual/backend.py)，种子 2、3、4 触发 UnStableError。种子 5 首次稳定，执行一次。小桶提起后未定位大桶，最后放回，计 FAIL。合并其余 49 题，成功率仍为 80%。
- 评分取自原生环境的成功标记。在线模型只接收任务原句、可见观测和机器人反馈。视频使用额外的离线机位，未提供给在线策略。动作回放不产生新的评测成绩。

## 逐题成绩

点击程序查看每一步 qpos 与关节反馈。保存的 MP4 为无字幕、无音轨的 1280 × 720 H.264，25 fps。按仿真时间播放，首尾共停留一秒，画面时长与在线耗时不同。可[下载整套素材](https://github.com/AlvinAi96/Roz/archive/refs/heads/media/robotwin-clean-50.zip)，解压后打开 `index.html`。前端可读取同目录的 `index.json`，用 `number` 对齐成绩、`video` 和 `poster` 定位相对路径、`sha256` 核验视频。

| 编号 | 任务 | 种子 | 原生结果 | 动作步 | 耗时（秒） | Token | 程序 | 视频 |
|---:|---|---:|---|---:|---:|---:|---|---|
| 01 | 双手抓住滚筒 | 2 | PASS | 21 | 91.46 | 137,639 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/01-grab_roller.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/01-grab_roller.mp4) |
| 02 | 双手抬锅 | 2 | PASS | 25 | 86.67 | 314,650 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/02-lift_pot.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/02-lift_pot.mp4) |
| 03 | 同时各拿起一瓶 | 2 | PASS | 34 | 91.99 | 128,850 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/03-pick_dual_bottles.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/03-pick_dual_bottles.mp4) |
| 04 | 同时拿起两个不同的瓶子 | 2 | PASS | 28 | 99.09 | 296,686 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/04-pick_diverse_bottles.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/04-pick_diverse_bottles.mp4) |
| 05 | 分别拿起汉堡和薯条并放到托盘上 | 2 | PASS | 50 | 127.14 | 775,078 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/05-place_burger_fries.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/05-place_burger_fries.mp4) |
| 06 | 双手各拿一罐并放入塑料盒 | 2 | PASS | 58 | 141.95 | 488,893 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/06-place_cans_plasticbox.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/06-place_cans_plasticbox.mp4) |
| 07 | 双手拿鞋放入鞋盒，鞋尖朝左 | 2 | FAIL | 119 | 446.99 | 1,502,286 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/07-place_dual_shoes.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/07-place_dual_shoes.mp4) |
| 08 | 左手抓红块，交给右手放到蓝垫上 | 2 | PASS | 87 | 166.03 | 429,501 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/08-handover_block.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/08-handover_block.mp4) |
| 09 | 一只手拿起麦克风并交给另一只手 | 2 | PASS | 68 | 197.10 | 1,803,357 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/09-handover_mic.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/09-handover_mic.mp4) |
| 10 | 左手转杯并放到中间，右手将杯挂到架上 | 2 | PASS | 92 | 204.91 | 812,662 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/10-hanging_mug.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/10-hanging_mug.mp4) |
| 11 | 一手抬住煎锅，另一手放入面包 | 2 | PASS | 68 | 141.90 | 745,804 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/11-place_bread_skillet.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/11-place_bread_skillet.mp4) |
| 12 | 一手把罐放入篮子，另一手提篮 | 2 | PASS | 74 | 149.18 | 721,628 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/12-place_can_basket.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/12-place_can_basket.mp4) |
| 13 | 一手把物体放入篮子，另一手抓篮并移开 | 2 | PASS | 72 | 162.16 | 1,416,629 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/13-place_object_basket.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/13-place_object_basket.mp4) |
| 14 | 一手持物，另一手开抽屉，再把物体放入 | 2 | FAIL | 76 | 178.39 | 1,251,087 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/14-put_object_cabinet.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/14-put_object_cabinet.mp4) |
| 15 | 分别拿起扫描器与物品并扫码 | 2 | FAIL | 37 | 174.88 | 937,934 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/15-scan_object.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/15-scan_object.mp4) |
| 16 | 红、绿、蓝积木从左到右排成一行 | 2 | PASS | 75 | 144.88 | 789,803 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/16-blocks_ranking_rgb.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/16-blocks_ranking_rgb.mp4) |
| 17 | 积木放到桌面中间，按从大到小排列 | 2 | PASS | 92 | 169.09 | 426,953 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/17-blocks_ranking_size.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/17-blocks_ranking_size.mp4) |
| 18 | 桌面中间堆两块积木，绿在红上 | 2 | PASS | 67 | 172.28 | 690,092 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/18-stack_blocks_two.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/18-stack_blocks_two.mp4) |
| 19 | 在桌面中间按红、绿、蓝顺序堆三块积木 | 2 | PASS | 106 | 189.55 | 1,146,361 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/19-stack_blocks_three.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/19-stack_blocks_three.mp4) |
| 20 | 叠两只碗 | 2 | PASS | 39 | 114.81 | 714,856 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/20-stack_bowls_two.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/20-stack_bowls_two.mp4) |
| 21 | 叠三只碗 | 2 | PASS | 76 | 166.15 | 313,874 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/21-stack_bowls_three.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/21-stack_bowls_three.mp4) |
| 22 | 按闹钟顶部按钮中央 | 2 | PASS | 18 | 77.51 | 441,621 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/22-click_alarmclock.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/22-click_alarmclock.mp4) |
| 23 | 按铃顶中央 | 2 | PASS | 12 | 66.32 | 239,505 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/23-click_bell.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/23-click_bell.mp4) |
| 24 | 按订书机 | 2 | PASS | 12 | 49.27 | 59,173 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/24-press_stapler.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/24-press_stapler.mp4) |
| 25 | 按开关 | 2 | PASS | 16 | 68.84 | 323,442 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/25-turn_switch.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/25-turn_switch.mp4) |
| 26 | 打开笔记本电脑 | 2 | PASS | 20 | 83.99 | 408,840 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/26-open_laptop.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/26-open_laptop.mp4) |
| 27 | 打开微波炉门 | 2 | PASS | 47 | 126.39 | 795,093 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/27-open_microwave.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/27-open_microwave.mp4) |
| 28 | 用合适的手拿起瓶子，瓶口朝上 | 2 | FAIL | 82 | 159.74 | 709,339 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/28-adjust_bottle.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/28-adjust_bottle.mp4) |
| 29 | 拿锤子敲积木 | 2 | PASS | 56 | 163.47 | 1,059,976 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/29-beat_block_hammer.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/29-beat_block_hammer.mp4) |
| 30 | 拿起小桶，把球倒入大桶 | 5 | FAIL | 29 | 105.76 | 225,101 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/30-dump_bin_bigbin.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/30-dump_bin_bigbin.mp4) |
| 31 | 转动二维码板，使二维码朝向机器人，放回并松手 | 2 | PASS | 45 | 129.60 | 580,395 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/31-rotate_qrcode.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/31-rotate_qrcode.mp4) |
| 32 | 摇晃瓶子 | 2 | PASS | 16 | 70.77 | 213,991 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/32-shake_bottle.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/32-shake_bottle.mp4) |
| 33 | 水平摇晃瓶子 | 2 | PASS | 16 | 52.80 | 214,814 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/33-shake_bottle_horizontally.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/33-shake_bottle_horizontally.mp4) |
| 34 | 拿印章在指定颜色垫子上盖章 | 2 | FAIL | 43 | 133.93 | 297,730 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/34-stamp_seal.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/34-stamp_seal.mp4) |
| 35 | 把罐子移到锅旁 | 2 | PASS | 36 | 86.95 | 398,187 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/35-move_can_pot.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/35-move_can_pot.mp4) |
| 36 | 把药瓶移到垫子上 | 2 | PASS | 26 | 79.69 | 136,477 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/36-move_pillbottle_pad.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/36-move_pillbottle_pad.mp4) |
| 37 | 将扑克牌向桌外移 | 2 | PASS | 39 | 119.93 | 211,337 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/37-move_playingcard_away.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/37-move_playingcard_away.mp4) |
| 38 | 把订书机移到彩垫上 | 2 | FAIL | 75 | 169.33 | 876,321 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/38-move_stapler_pad.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/38-move_stapler_pad.mp4) |
| 39 | 把 A 放到 B 左侧 | 2 | PASS | 29 | 103.06 | 395,136 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/39-place_a2b_left.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/39-place_a2b_left.mp4) |
| 40 | 把 A 放到 B 右侧 | 2 | FAIL | 55 | 137.09 | 500,335 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/40-place_a2b_right.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/40-place_a2b_right.mp4) |
| 41 | 把桌上所有面包放入篮子 | 2 | PASS | 64 | 121.13 | 251,700 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/41-place_bread_basket.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/41-place_bread_basket.mp4) |
| 42 | 把容器放到盘子上 | 2 | PASS | 32 | 86.39 | 133,188 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/42-place_container_plate.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/42-place_container_plate.mp4) |
| 43 | 将空杯放到杯垫上 | 2 | PASS | 29 | 83.60 | 293,592 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/43-place_empty_cup.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/43-place_empty_cup.mp4) |
| 44 | 把风扇放在彩垫上并朝向机器人 | 2 | PASS | 45 | 146.49 | 613,060 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/44-place_fan.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/44-place_fan.mp4) |
| 45 | 把鼠标放到彩垫上 | 2 | PASS | 30 | 108.24 | 236,847 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/45-place_mouse_pad.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/45-place_mouse_pad.mp4) |
| 46 | 把物体放到秤上 | 2 | PASS | 32 | 87.77 | 134,690 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/46-place_object_scale.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/46-place_object_scale.mp4) |
| 47 | 把物体放到支架上 | 2 | PASS | 34 | 83.40 | 129,242 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/47-place_object_stand.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/47-place_object_stand.mp4) |
| 48 | 把手机放到手机架上 | 2 | PASS | 53 | 170.95 | 395,278 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/48-place_phone_stand.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/48-place_phone_stand.mp4) |
| 49 | 把鞋放到垫子上 | 2 | FAIL | 45 | 108.89 | 608,595 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/49-place_shoe.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/49-place_shoe.mp4) |
| 50 | 把桌上的瓶子放入左边的垃圾桶 | 2 | FAIL | 151 | 214.89 | 901,289 | [JSON](../artifacts/acceptance/robotwin-clean-50/programs/50-put_bottles_dustbin.json) | [MP4](https://github.com/AlvinAi96/Roz/blob/media/robotwin-clean-50/50-put_bottles_dustbin.mp4) |
