# RoboTwin 2.0 的 50 个任务

[回到 Roz 双臂实验](dual-arm.md) · [官方任务说明](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction) · [官方步数上限](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/env_cfg/task_config/_eval_step_limit.yml) · [排行榜](https://robotwin-platform.github.io/leaderboard)

**按公开任务原句，15 题明确要求双臂配合，另 35 题只要求单臂或没有明确分工。** 这是 Roz 对 `full_description` 的人工归类，前四组属于明确双臂任务。未指定双臂的题也可能需要换手。中文概述仅供阅读，在线模型只收到基准的原始任务描述和通用工具说明。

官方榜单在 Aloha-AgileX 上分别评测 Clean 和 Randomized，每题每种环境 100 次，共 10,000 次。按[项目说明](https://robotwin-platform.github.io/)，随机化覆盖干扰物、背景、灯光、桌高和指令表述。下表的步数是单回合动作上限，不是耗时、难度或模型调用次数。本轮全部任务的执行结果见[逐题明细](robotwin-clean-50.md)。

## 两臂共同操作同一物体（2 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 1 | [`grab_roller`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/grab_roller.json) | 双手抓住滚筒 | 400 |
| 2 | [`lift_pot`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/lift_pot.json) | 双手抬锅 | 400 |

## 两臂各操作一件物体（5 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 3 | [`pick_dual_bottles`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/pick_dual_bottles.json) | 同时各拿起一瓶 | 400 |
| 4 | [`pick_diverse_bottles`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/pick_diverse_bottles.json) | 同时拿起两个不同的瓶子 | 400 |
| 5 | [`place_burger_fries`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_burger_fries.json) | 分别拿起汉堡和薯条并放到托盘上 | 500 |
| 6 | [`place_cans_plasticbox`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_cans_plasticbox.json) | 双手各拿一罐并放入塑料盒 | 800 |
| 7 | [`place_dual_shoes`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_dual_shoes.json) | 双手拿鞋放入鞋盒，鞋尖朝左 | 600 |

## 左右手直接交接（2 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 8 | [`handover_block`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/handover_block.json) | 左手抓红块，交给右手放到蓝垫上 | 800 |
| 9 | [`handover_mic`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/handover_mic.json) | 一只手拿起麦克风并交给另一只手 | 600 |

## 双臂分工与接续（6 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 10 | [`hanging_mug`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/hanging_mug.json) | 左手转杯并放到中间，右手将杯挂到架上 | 900 |
| 11 | [`place_bread_skillet`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_bread_skillet.json) | 一手抬住煎锅，另一手放入面包 | 500 |
| 12 | [`place_can_basket`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_can_basket.json) | 一手把罐放入篮子，另一手提篮 | 700 |
| 13 | [`place_object_basket`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_object_basket.json) | 一手把物体放入篮子，另一手抓篮并移开 | 700 |
| 14 | [`put_object_cabinet`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/put_object_cabinet.json) | 一手持物，另一手开抽屉，再把物体放入 | 700 |
| 15 | [`scan_object`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/scan_object.json) | 分别拿起扫描器与物品并扫码 | 500 |

## 排序与堆叠（6 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 16 | [`blocks_ranking_rgb`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/blocks_ranking_rgb.json) | 红、绿、蓝积木从左到右排成一行 | 1200 |
| 17 | [`blocks_ranking_size`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/blocks_ranking_size.json) | 积木放到桌面中间，按从大到小排列 | 1200 |
| 18 | [`stack_blocks_two`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/stack_blocks_two.json) | 桌面中间堆两块积木，绿在红上 | 800 |
| 19 | [`stack_blocks_three`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/stack_blocks_three.json) | 在桌面中间按红、绿、蓝顺序堆三块积木 | 1200 |
| 20 | [`stack_bowls_two`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/stack_bowls_two.json) | 叠两只碗 | 900 |
| 21 | [`stack_bowls_three`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/stack_bowls_three.json) | 叠三只碗 | 1200 |

## 按压与开合（6 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 22 | [`click_alarmclock`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/click_alarmclock.json) | 按闹钟顶部按钮中央 | 400 |
| 23 | [`click_bell`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/click_bell.json) | 按铃顶中央 | 400 |
| 24 | [`press_stapler`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/press_stapler.json) | 按订书机 | 400 |
| 25 | [`turn_switch`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/turn_switch.json) | 按开关 | 400 |
| 26 | [`open_laptop`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/open_laptop.json) | 打开笔记本电脑 | 700 |
| 27 | [`open_microwave`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/open_microwave.json) | 打开微波炉门 | 1500 |

## 姿态、工具与动态操作（7 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 28 | [`adjust_bottle`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/adjust_bottle.json) | 用合适的手拿起瓶子，瓶口朝上 | 400 |
| 29 | [`beat_block_hammer`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/beat_block_hammer.json) | 拿锤子敲积木 | 400 |
| 30 | [`dump_bin_bigbin`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/dump_bin_bigbin.json) | 拿起小桶，把球倒入大桶 | 600 |
| 31 | [`rotate_qrcode`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/rotate_qrcode.json) | 转动二维码板，使二维码朝向机器人，放回并松手 | 400 |
| 32 | [`shake_bottle`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/shake_bottle.json) | 摇晃瓶子 | 700 |
| 33 | [`shake_bottle_horizontally`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/shake_bottle_horizontally.json) | 水平摇晃瓶子 | 700 |
| 34 | [`stamp_seal`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/stamp_seal.json) | 拿印章在指定颜色垫子上盖章 | 400 |

## 抓取、放置与相对位置（16 题）

| 编号 | 任务原文 | 中文概述 | 步数上限 |
|---:|---|---|---:|
| 35 | [`move_can_pot`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/move_can_pot.json) | 把罐子移到锅旁 | 400 |
| 36 | [`move_pillbottle_pad`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/move_pillbottle_pad.json) | 把药瓶移到垫子上 | 400 |
| 37 | [`move_playingcard_away`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/move_playingcard_away.json) | 将扑克牌向桌外移 | 400 |
| 38 | [`move_stapler_pad`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/move_stapler_pad.json) | 把订书机移到彩垫上 | 400 |
| 39 | [`place_a2b_left`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_a2b_left.json) | 把 A 放到 B 左侧 | 400 |
| 40 | [`place_a2b_right`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_a2b_right.json) | 把 A 放到 B 右侧 | 400 |
| 41 | [`place_bread_basket`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_bread_basket.json) | 把桌上所有面包放入篮子 | 700 |
| 42 | [`place_container_plate`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_container_plate.json) | 把容器放到盘子上 | 400 |
| 43 | [`place_empty_cup`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_empty_cup.json) | 将空杯放到杯垫上 | 500 |
| 44 | [`place_fan`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_fan.json) | 把风扇放在彩垫上并朝向机器人 | 400 |
| 45 | [`place_mouse_pad`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_mouse_pad.json) | 把鼠标放到彩垫上 | 400 |
| 46 | [`place_object_scale`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_object_scale.json) | 把物体放到秤上 | 400 |
| 47 | [`place_object_stand`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_object_stand.json) | 把物体放到支架上 | 400 |
| 48 | [`place_phone_stand`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_phone_stand.json) | 把手机放到手机架上 | 400 |
| 49 | [`place_shoe`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/place_shoe.json) | 把鞋放到垫子上 | 500 |
| 50 | [`put_bottles_dustbin`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/put_bottles_dustbin.json) | 把桌上的瓶子放入左边的垃圾桶 | 1700 |
