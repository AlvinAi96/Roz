# RoboTwin

[实验总览](README.md) · [环境与运行](../../scripts/robotwin/README.md) · [基准实现](../../src/roz/benchmarks/robotwin/README.md)

**通过 36/50（72.0%）**。平均每回合 154.2 秒、276,040 Token，估价 0.262 美元。

## 基准介绍

两只机械臂共同搬运、交接物品或完成需要配合的操作。

[项目](https://robotwin-platform.github.io/) · [源码](https://github.com/RoboTwin-Platform/RoboTwin) · [榜单](https://robotwin-platform.github.io/leaderboard)

| 项目 | 说明 |
|---|---|
| 硬件平台 | Aloha-AgileX 双臂，各带一个夹爪 |
| 仿真环境 | RoboTwin 2.0，SAPIEN 3.0.0b1，`demo_clean` |
| 可用观测 | 头部 RGB-D 相机、标定、双臂关节和夹爪反馈 |
| 任务规模 | 50 项双臂任务。下表按动作分为六组，分组仅方便查找 |

## 评测方法

**官方评测**　[官方榜单](https://robotwin-platform.github.io/leaderboard)指定 Aloha-AgileX 每题 50 条 Clean 训练示范，在 Clean 和 Randomized 条件下每题分别评测 100 次。

**Roz 评测**　50 题各跑 1 次，只用 Clean 场景。

- **初态**　每题从 2 开始。仅在原生初始化抛出 `UnStableError` 时顺延，最多检查 50 个种子。记录跳过的种子和实际使用值。
- **上限**　外层请求和内部操作各 32 次，控制步上限沿用各题配置，模型会话 480 秒。
- **判分**　模型结束或步数用尽后，宿主读取[原生判定](../../src/roz/benchmarks/robotwin/backend.py)。闹钟、铃和订书机另记瞬时触发，策略看不到此记录。

训练条件、场景覆盖和样本量与榜单不同。一次成功无法估计随机场景成功率，结果仅供参考。

[任务清单](../../configs/robotwin/tasks.json) · [预算与初态](../../configs/robotwin/run.json) · [允许的工具](../../configs/robotwin/tools.json)

## 结果汇总

| 任务类型 | 本组首题指令 | 首题视频 | 通过 | 人工复核 |
| --- | --- | --- | --- | --- |
| 抓取抬升 | 双手抓住滚筒 | `001` | 4/4（100.0%） | 待复核 4 例 |
| 协作与交接 | 同时拿起汉堡和薯条并放上托盘 | `005` | 6/11（54.5%） | 待复核 11 例 |
| 排列与堆叠 | 按红绿蓝顺序从左到右排列积木 | `016` | 5/6（83.3%） | 待复核 6 例 |
| 按压与开合 | 按闹钟顶部按钮 | `022` | 4/6（66.7%） | 待复核 6 例 |
| 姿态与工具 | 提起瓶子并让瓶口朝上 | `028` | 5/7（71.4%） | 待复核 7 例 |
| 移动与放置 | 把罐子移到锅旁 | `035` | 12/16（75.0%） | 待复核 16 例 |

## 逐题结果

视频与私有复核包用相同的三位编号，公开仓库不含录像。中文指令为简写，原文见表后。人工复核单独记录，不改变原生判分。初始化不稳定共跳过 3 个种子。跳过记录为 030（{'seed': 2, 'reason': 'Objects is unstable in seed(2), unstable objects: garbage'}, {'seed': 3, 'reason': 'Objects is unstable in seed(3), unstable objects: garbage, garbage, garbage, garbage, garbage'}, {'seed': 4, 'reason': 'Objects is unstable in seed(4), unstable objects: garbage, garbage, garbage, garbage, garbage'}）。

| 类型 | 种子 | 任务指令 | 视频 | 判定 | 人工复核 |
| --- | --- | --- | --- | --- | --- |
| 抓取抬升 | 2 | 双手抓住滚筒 | `001` | 通过 | 待复核 |
| 抓取抬升 | 2 | 双手抬起锅 | `002` | 通过 | 待复核 |
| 抓取抬升 | 2 | 两臂同时各拿一瓶 | `003` | 通过 | 待复核 |
| 抓取抬升 | 2 | 两臂同时拿起两种不同的瓶子 | `004` | 通过 | 待复核 |
| 协作与交接 | 2 | 同时拿起汉堡和薯条并放上托盘 | `005` | 通过 | 待复核 |
| 协作与交接 | 2 | 双臂同时拿起两罐，放入塑料盒 | `006` | 通过 | 待复核 |
| 协作与交接 | 2 | 把两只鞋鞋尖朝左放入鞋盒 | `007` | 失败 | 待复核 |
| 协作与交接 | 2 | 左手抓红块，交给右手放到蓝垫 | `008` | 通过 | 待复核 |
| 协作与交接 | 2 | 把麦克风从一只手递给另一只手 | `009` | 失败 | 待复核 |
| 协作与交接 | 2 | 左手转杯放到桌中，右手挂杯 | `010` | 失败 | 待复核 |
| 协作与交接 | 2 | 一手端锅，另一手放面包 | `011` | 通过 | 待复核 |
| 协作与交接 | 2 | 一手把罐子放进篮子，另一手提篮 | `012` | 通过 | 待复核 |
| 协作与交接 | 2 | 一手把物体放入篮子，另一手稍移篮子 | `013` | 失败 | 待复核 |
| 协作与交接 | 2 | 一手持物，另一手拉开抽屉再放入 | `014` | 通过 | 待复核 |
| 协作与交接 | 2 | 双手同时拿起扫码器和物品，完成扫码 | `015` | 失败 | 待复核 |
| 排列与堆叠 | 2 | 按红绿蓝顺序从左到右排列积木 | `016` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央从左到右按大小降序排积木 | `017` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央把绿块叠在红块上 | `018` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央从下到上叠红、绿、蓝积木 | `019` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 叠两个碗 | `020` | 失败 | 待复核 |
| 排列与堆叠 | 2 | 叠三个碗 | `021` | 通过 | 待复核 |
| 按压与开合 | 2 | 按闹钟顶部按钮 | `022` | 通过 | 待复核 |
| 按压与开合 | 2 | 按铃 | `023` | 通过 | 待复核 |
| 按压与开合 | 2 | 按压订书机 | `024` | 通过 | 待复核 |
| 按压与开合 | 2 | 按开关 | `025` | 通过 | 待复核 |
| 按压与开合 | 2 | 打开笔记本电脑 | `026` | 失败 | 待复核 |
| 按压与开合 | 2 | 打开微波炉门 | `027` | 失败 | 待复核 |
| 姿态与工具 | 2 | 提起瓶子并让瓶口朝上 | `028` | 通过 | 待复核 |
| 姿态与工具 | 2 | 用锤子敲击积木 | `029` | 失败 | 待复核 |
| 姿态与工具 | 5 | 把小桶里的球倒进大桶 | `030` | 失败 | 待复核 |
| 姿态与工具 | 2 | 将二维码转向机器人再放回桌上 | `031` | 通过 | 待复核 |
| 姿态与工具 | 2 | 摇晃瓶子 | `032` | 通过 | 待复核 |
| 姿态与工具 | 2 | 水平摇晃瓶子 | `033` | 通过 | 待复核 |
| 姿态与工具 | 2 | 在指定色垫上盖章 | `034` | 通过 | 待复核 |
| 移动与放置 | 2 | 把罐子移到锅旁 | `035` | 通过 | 待复核 |
| 移动与放置 | 2 | 把药瓶放到垫子上 | `036` | 通过 | 待复核 |
| 移动与放置 | 2 | 把扑克牌移出桌面 | `037` | 通过 | 待复核 |
| 移动与放置 | 2 | 把订书机放到色垫上 | `038` | 失败 | 待复核 |
| 移动与放置 | 2 | 把 A 放到 B 左侧 | `039` | 通过 | 待复核 |
| 移动与放置 | 2 | 把 A 放到 B 右侧 | `040` | 失败 | 待复核 |
| 移动与放置 | 2 | 把所有面包放入篮子 | `041` | 失败 | 待复核 |
| 移动与放置 | 2 | 把容器放到盘子上 | `042` | 通过 | 待复核 |
| 移动与放置 | 2 | 把空杯放到杯垫上 | `043` | 通过 | 待复核 |
| 移动与放置 | 2 | 把风扇朝向机器人放到色垫上 | `044` | 通过 | 待复核 |
| 移动与放置 | 2 | 把鼠标放到色垫上 | `045` | 通过 | 待复核 |
| 移动与放置 | 2 | 把物品放到秤上 | `046` | 通过 | 待复核 |
| 移动与放置 | 2 | 把物品放到支架上 | `047` | 通过 | 待复核 |
| 移动与放置 | 2 | 把手机放到手机架上 | `048` | 通过 | 待复核 |
| 移动与放置 | 2 | 把鞋放到垫子上 | `049` | 失败 | 待复核 |
| 移动与放置 | 2 | 把瓶子放进桌子左侧垃圾桶 | `050` | 通过 | 待复核 |

<details>
<summary>任务名、实际初态和指令原文</summary>

| 视频 | 任务名 | 种子 | 指令 |
| --- | --- | --- | --- |
| `001` | `grab_roller` | 2 | use both arms to grab the roller on the table |
| `002` | `lift_pot` | 2 | use BOTH!!! arms to lift the pot |
| `003` | `pick_dual_bottles` | 2 | simultaneously pick up one bottle with each arm |
| `004` | `pick_diverse_bottles` | 2 | simultaneously pick up the two different bottles, one with each arm |
| `005` | `place_burger_fries` | 2 | simultaneously pick up the hamburger and fries with both arms, then place both foods on the tray |
| `006` | `place_cans_plasticbox` | 2 | simultaneously pick up both cans with separate arms, then place the left can and right can into the plastic box |
| `007` | `place_dual_shoes` | 2 | use both arms to pick up the two shoes on the table and put them in the shoebox, with the shoe tip pointing to the left |
| `008` | `handover_block` | 2 | use the left arm to grasp the red block on the table, handover it to the right arm and place it on the blue pad |
| `009` | `handover_mic` | 2 | Use one arm to grasp the microphone on the table and handover it to the other arm |
| `010` | `hanging_mug` | 2 | Use left arm to pick the mug on the table, rotate the mug and put the mug down in the middle of the table, use the right arm to pick the mug and hang it onto the rack. |
| `011` | `place_bread_skillet` | 2 | use one arm to lift and hold the skillet while the other arm places the bread into it |
| `012` | `place_can_basket` | 2 | use one arm to pick up the can, put it into the basket, and use another arm to lift the basket |
| `013` | `place_object_basket` | 2 | use one arm to grab the target object and put it in the basket, then use the other arm to grab the basket, and finally move the basket slightly away |
| `014` | `put_object_cabinet` | 2 | use one arm to hold the object and the other arm to open the cabinet drawer, then place the object inside |
| `015` | `scan_object` | 2 | simultaneously pick up the scanner and the object with separate arms, then scan the object |
| `016` | `blocks_ranking_rgb` | 2 | &lt;Place&gt; the red block, green block, and blue block &lt;in the order&gt; of red, green, and blue from left to right, &lt;placing in a row&gt;. |
| `017` | `blocks_ranking_size` | 2 | there are three blocks on the table, the color of the blocks is random, move the blocks to the center of the table, and arrange them from largest to smallest, from left to right |
| `018` | `stack_blocks_two` | 2 | there are two blocks on the table, the color of the blocks is &lt;red, green&gt;, &lt;move the blocks to the center of the table&gt;, and &lt;stack the geen block on the red block&gt; |
| `019` | `stack_blocks_three` | 2 | build a three-block stack at the center by placing the red block first, the green block on red, and the blue block on green |
| `020` | `stack_bowls_two` | 2 | stack the two bowls on top of each other |
| `021` | `stack_bowls_three` | 2 | stack the three bowls on top of each other |
| `022` | `click_alarmclock` | 2 | click the alarm clock's center of the top side button on the table |
| `023` | `click_bell` | 2 | click the &lt;bell's top center&gt; on the table |
| `024` | `press_stapler` | 2 | Use one arm to press the stapler. |
| `025` | `turn_switch` | 2 | use the robotic arm to click the switch |
| `026` | `open_laptop` | 2 | use one arm to open the laptop |
| `027` | `open_microwave` | 2 | Use one arm to open the microwave. |
| `028` | `adjust_bottle` | 2 | Pick up the bottle on the table head-up with the correct arm |
| `029` | `beat_block_hammer` | 2 | there is a hammer and a block on the table, use the arm to &lt;grab the hammer&gt; and &lt;beat the block&gt; |
| `030` | `dump_bin_bigbin` | 5 | Grab the small bin and pour the balls into the big bin |
| `031` | `rotate_qrcode` | 2 | Use arm to catch the qrcode board on the table, pick it up, rotate to let the qrcode face towards you, then put it back on the table and release it |
| `032` | `shake_bottle` | 2 | Shake the bottle with proper arm |
| `033` | `shake_bottle_horizontally` | 2 | Shake the bottle horizontally with proper arm |
| `034` | `stamp_seal` | 2 | Grab the stamp and stamp onto the specific color mat |
| `035` | `move_can_pot` | 2 | there is a can and a pot on the table, use one arm to &lt;pick up the can&gt; and &lt;move it to beside the pot&gt; |
| `036` | `move_pillbottle_pad` | 2 | Use one arm to pick the pillbottle and place it onto the pad. |
| `037` | `move_playingcard_away` | 2 | use the arm to &lt;pick up the playing card&gt; and &lt;move it away from the table&gt;.For example, if the playing card is on the outward side of the table, you should move it further outward side of the table. |
| `038` | `move_stapler_pad` | 2 | use appropriate arm to move the stapler to a colored mat |
| `039` | `place_a2b_left` | 2 | use appropriate arm to place object A on the left of object B |
| `040` | `place_a2b_right` | 2 | use appropriate arm to place object A on the right of object B |
| `041` | `place_bread_basket` | 2 | place every bread on the table into the basket, using the available arm or arms |
| `042` | `place_container_plate` | 2 | place the container onto the plate |
| `043` | `place_empty_cup` | 2 | use an arm to place the empty cup on the coaster |
| `044` | `place_fan` | 2 | grab the fan and place it on a colored mat, &lt;make sure the fan is facing the robot!(THIS MUST BE REFERRED TO&gt; |
| `045` | `place_mouse_pad` | 2 | grab the mouse and place it on a colored mat |
| `046` | `place_object_scale` | 2 | use one arm to grab the object and put it on the scale |
| `047` | `place_object_stand` | 2 | use appropriate arm to place the object on the stand |
| `048` | `place_phone_stand` | 2 | pick up the phone and put it on the phone stand |
| `049` | `place_shoe` | 2 | use one arm to grab the shoe from the table and place it on the mat |
| `050` | `put_bottles_dustbin` | 2 | use arms to grab the bottles and put them into the dustbin to the left of the table |

</details>

<details>
<summary>逐题耗时、Token 和估价</summary>

耗时含启动和等待模型回复。推理请求按模型服务回执统计，与工具调用分开计数。美元金额按用量估算。

| 视频 | 秒 | Token | 推理请求 | 图像 | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| `001` | 107.8 | 134,622 | 13 | 8 | 0.179 |
| `002` | 142.3 | 172,279 | 16 | 9 | 0.208 |
| `003` | 110.6 | 131,860 | 13 | 7 | 0.165 |
| `004` | 114.0 | 132,522 | 12 | 6 | 0.185 |
| `005` | 137.4 | 187,689 | 17 | 11 | 0.225 |
| `006` | 154.5 | 226,203 | 20 | 13 | 0.247 |
| `007` | 198.5 | 333,519 | 26 | 17 | 0.317 |
| `008` | 167.7 | 298,062 | 25 | 14 | 0.238 |
| `009` | 189.5 | 380,326 | 31 | 20 | 0.334 |
| `010` | 212.5 | 415,088 | 32 | 19 | 0.379 |
| `011` | 170.9 | 353,179 | 29 | 14 | 0.320 |
| `012` | 179.3 | 344,013 | 28 | 15 | 0.316 |
| `013` | 212.8 | 477,741 | 35 | 21 | 0.402 |
| `014` | 196.3 | 520,021 | 30 | 19 | 0.434 |
| `015` | 176.0 | 334,105 | 27 | 14 | 0.312 |
| `016` | 172.2 | 252,237 | 21 | 13 | 0.265 |
| `017` | 164.5 | 301,006 | 25 | 17 | 0.295 |
| `018` | 162.1 | 357,925 | 29 | 17 | 0.267 |
| `019` | 189.2 | 438,770 | 32 | 24 | 0.323 |
| `020` | 180.5 | 383,823 | 29 | 14 | 0.349 |
| `021` | 203.6 | 438,902 | 33 | 21 | 0.372 |
| `022` | 138.8 | 245,477 | 22 | 13 | 0.252 |
| `023` | 86.5 | 86,656 | 9 | 6 | 0.081 |
| `024` | 194.0 | 411,388 | 32 | 23 | 0.361 |
| `025` | 93.2 | 108,909 | 11 | 5 | 0.152 |
| `026` | 113.6 | 134,247 | 13 | 7 | 0.127 |
| `027` | 189.1 | 440,792 | 33 | 24 | 0.370 |
| `028` | 138.0 | 188,630 | 18 | 9 | 0.211 |
| `029` | 153.9 | 276,347 | 24 | 14 | 0.277 |
| `030` | 204.6 | 437,841 | 30 | 14 | 0.398 |
| `031` | 149.2 | 262,921 | 23 | 13 | 0.209 |
| `032` | 137.1 | 173,423 | 17 | 9 | 0.209 |
| `033` | 118.2 | 129,383 | 13 | 8 | 0.139 |
| `034` | 139.4 | 219,531 | 20 | 12 | 0.174 |
| `035` | 113.8 | 145,288 | 14 | 7 | 0.180 |
| `036` | 133.3 | 238,048 | 22 | 9 | 0.236 |
| `037` | 131.5 | 190,666 | 18 | 9 | 0.210 |
| `038` | 107.0 | 119,414 | 12 | 7 | 0.157 |
| `039` | 101.0 | 102,782 | 10 | 7 | 0.157 |
| `040` | 166.0 | 338,402 | 28 | 15 | 0.306 |
| `041` | 222.6 | 562,802 | 41 | 22 | 0.438 |
| `042` | 111.7 | 137,436 | 13 | 7 | 0.172 |
| `043` | 125.4 | 166,966 | 16 | 9 | 0.201 |
| `044` | 156.7 | 306,106 | 26 | 12 | 0.291 |
| `045` | 120.5 | 194,375 | 18 | 12 | 0.182 |
| `046` | 142.7 | 282,171 | 24 | 10 | 0.275 |
| `047` | 128.6 | 195,326 | 18 | 11 | 0.205 |
| `048` | 195.0 | 423,767 | 32 | 17 | 0.386 |
| `049` | 149.2 | 250,124 | 21 | 10 | 0.256 |
| `050` | 208.7 | 418,865 | 32 | 21 | 0.359 |

</details>

## 与上次全量对照

与上次全量对齐了 50 个初态，通过数从 35 变为 36。编号对应本次录像。

- 转为成功（5）　`012`、`021`、`028`、`042`、`050`
- 转为失败（4）　`010`、`020`、`027`、`029`
- 仍未通过（10）　`007`、`009`、`013`、`015`、`026`、`030`、`038`、`040`、`041`、`049`

| 范围 | 回合 | 平均秒 | 平均 Token |
| --- | --- | --- | --- |
| 全部同初态 | 50 | 153.8 → 154.2（+0.3%） | 282,778 → 276,040（-2.4%） |
| 两次都通过 | 31 | 141.7 → 141.8（+0.1%） | 244,908 → 238,373（-2.7%） |

在两次都通过的 31 题中，9 题用时和 Token 都减少。

<details>
<summary>逐题核对动作、推理请求与开销</summary>

左为上次全量，右为本次。相同的值只写一次。

| 视频 | 判定 | 控制步 | 推理请求 | 秒 | Token |
| --- | --- | --- | --- | --- | --- |
| `001` | 通过 | 25 → 28 | 11 → 13 | 100.1 → 107.8 | 104,923 → 134,622 |
| `002` | 通过 | 26 → 29 | 20 → 16 | 136.2 → 142.3 | 214,756 → 172,279 |
| `003` | 通过 | 34 → 37 | 12 → 13 | 104.9 → 110.6 | 114,976 → 131,860 |
| `004` | 通过 | 29 | 13 → 12 | 114.2 → 114.0 | 130,442 → 132,522 |
| `005` | 通过 | 48 → 74 | 24 → 17 | 160.1 → 137.4 | 272,656 → 187,689 |
| `006` | 通过 | 74 → 73 | 21 → 20 | 150.6 → 154.5 | 231,716 → 226,203 |
| `007` | 失败 | 91 → 90 | 29 → 26 | 193.1 → 198.5 | 367,200 → 333,519 |
| `008` | 通过 | 97 → 99 | 25 | 169.3 → 167.7 | 283,374 → 298,062 |
| `009` | 失败 | 77 → 86 | 34 → 31 | 188.4 → 189.5 | 430,065 → 380,326 |
| `010` | 通过 → 失败 | 94 → 107 | 31 → 32 | 209.8 → 212.5 | 453,836 → 415,088 |
| `011` | 通过 | 59 → 47 | 29 | 173.7 → 170.9 | 348,429 → 353,179 |
| `012` | 失败 → 通过 | 89 → 77 | 36 → 28 | 195.5 → 179.3 | 459,901 → 344,013 |
| `013` | 失败 | 78 → 99 | 30 → 35 | 169.3 → 212.8 | 370,987 → 477,741 |
| `014` | 通过 | 90 → 72 | 35 → 30 | 245.5 → 196.3 | 477,187 → 520,021 |
| `015` | 失败 | 61 → 53 | 30 → 27 | 201.9 → 176.0 | 376,003 → 334,105 |
| `016` | 通过 | 96 → 113 | 41 → 21 | 199.3 → 172.2 | 521,581 → 252,237 |
| `017` | 通过 | 106 → 107 | 29 → 25 | 175.5 → 164.5 | 348,959 → 301,006 |
| `018` | 通过 | 70 → 61 | 24 → 29 | 149.8 → 162.1 | 279,484 → 357,925 |
| `019` | 通过 | 116 → 96 | 33 → 32 | 184.8 → 189.2 | 414,382 → 438,770 |
| `020` | 通过 → 失败 | 73 → 63 | 38 → 29 | 177.7 → 180.5 | 452,029 → 383,823 |
| `021` | 失败 → 通过 | 81 → 116 | 30 → 33 | 180.1 → 203.6 | 380,009 → 438,902 |
| `022` | 通过 | 14 → 39 | 11 → 22 | 93.0 → 138.8 | 110,102 → 245,477 |
| `023` | 通过 | 42 → 18 | 23 → 9 | 134.3 → 86.5 | 242,219 → 86,656 |
| `024` | 通过 | 86 → 102 | 32 | 177.8 → 194.0 | 394,436 → 411,388 |
| `025` | 通过 | 22 → 20 | 9 → 11 | 91.7 → 93.2 | 84,192 → 108,909 |
| `026` | 失败 | 32 → 28 | 16 → 13 | 117.3 → 113.6 | 164,807 → 134,247 |
| `027` | 通过 → 失败 | 63 → 82 | 26 → 33 | 152.3 → 189.1 | 307,476 → 440,792 |
| `028` | 失败 → 通过 | 61 → 47 | 21 → 18 | 138.2 → 138.0 | 224,574 → 188,630 |
| `029` | 通过 → 失败 | 44 → 68 | 33 → 24 | 180.7 → 153.9 | 414,660 → 276,347 |
| `030` | 失败 | 125 → 79 | 36 → 30 | 255.7 → 204.6 | 496,920 → 437,841 |
| `031` | 通过 | 58 → 49 | 26 → 23 | 168.7 → 149.2 | 303,662 → 262,921 |
| `032` | 通过 | 51 → 69 | 12 → 17 | 103.4 → 137.1 | 112,415 → 173,423 |
| `033` | 通过 | 57 → 64 | 13 | 103.5 → 118.2 | 129,866 → 129,383 |
| `034` | 通过 | 31 → 34 | 19 → 20 | 120.2 → 139.4 | 200,376 → 219,531 |
| `035` | 通过 | 45 → 41 | 18 → 14 | 124.2 → 113.8 | 187,972 → 145,288 |
| `036` | 通过 | 41 → 31 | 16 → 22 | 110.7 → 133.3 | 156,125 → 238,048 |
| `037` | 通过 | 45 → 38 | 16 → 18 | 118.0 → 131.5 | 167,231 → 190,666 |
| `038` | 失败 | 34 → 33 | 17 → 12 | 108.6 → 107.0 | 169,590 → 119,414 |
| `039` | 通过 | 46 → 32 | 14 → 10 | 109.1 → 101.0 | 140,394 → 102,782 |
| `040` | 失败 | 53 → 63 | 22 → 28 | 138.1 → 166.0 | 236,665 → 338,402 |
| `041` | 失败 | 111 → 104 | 31 → 41 | 188.9 → 222.6 | 386,962 → 562,802 |
| `042` | 失败 → 通过 | 53 → 44 | 25 → 13 | 154.2 → 111.7 | 300,008 → 137,436 |
| `043` | 通过 | 49 → 46 | 15 → 16 | 112.5 → 125.4 | 158,487 → 166,966 |
| `044` | 通过 | 48 → 47 | 21 → 26 | 145.0 → 156.7 | 241,040 → 306,106 |
| `045` | 通过 | 44 → 39 | 24 → 18 | 138.1 → 120.5 | 271,686 → 194,375 |
| `046` | 通过 | 57 → 36 | 30 → 24 | 165.2 → 142.7 | 377,273 → 282,171 |
| `047` | 通过 | 42 → 41 | 16 → 18 | 112.0 → 128.6 | 164,237 → 195,326 |
| `048` | 通过 | 55 → 59 | 31 → 32 | 199.7 → 195.0 | 407,558 → 423,767 |
| `049` | 失败 | 44 → 45 | 19 → 21 | 137.8 → 149.2 | 205,353 → 250,124 |
| `050` | 失败 → 通过 | 183 → 174 | 28 → 32 | 209.3 → 208.7 | 349,715 → 418,865 |

</details>

<details>
<summary>上次失败的 15 题中，本次 5 题通过</summary>

按上次录像初判分组。待判表示不能确认动作满足指令。疑似判据差异表示动作看似完成，评分另有条件。两类仍按原生失败计。

**上次执行未完 · 本次通过 2/4**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `021` | 叠三个碗 | 下降时堆叠失稳 | 通过 |
| `030` | 把小桶里的球倒进大桶 | 倾倒未完成 | 疑似判据差异 |
| `041` | 把所有面包放入篮子 | 松爪后放置失稳 | 执行未完 |
| `050` | 把瓶子放进桌子左侧垃圾桶 | 漏取滚动的瓶子 | 通过 |

**上次待判 · 本次通过 2/4**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `015` | 双手同时拿起扫码器和物品，完成扫码 | 扫描距离 | 执行未完 |
| `028` | 提起瓶子并让瓶口朝上 | 横向位置 | 通过 |
| `040` | 把 A 放到 B 右侧 | 物体指代相反 | 待判 |
| `042` | 把容器放到盘子上 | 放置时翻转 | 通过 |

**上次疑似判据差异 · 本次通过 1/7**

| 视频 | 任务 | 上次观察 | 本次 |
| --- | --- | --- | --- |
| `007` | 把两只鞋鞋尖朝左放入鞋盒 | 盒内位置对调 | 疑似判据差异 |
| `009` | 把麦克风从一只手递给另一只手 | 交接高度不足 | 执行未完 |
| `012` | 一手把罐子放进篮子，另一手提篮 | 篮内位置 | 通过 |
| `013` | 一手把物体放入篮子，另一手稍移篮子 | 终局高度和接触 | 疑似判据差异 |
| `026` | 打开笔记本电脑 | 撤手距离 | 疑似判据差异 |
| `038` | 把订书机放到色垫上 | 放置朝向 | 疑似判据差异 |
| `049` | 把鞋放到垫子上 | 朝向与判据不符 | 疑似判据差异 |

只比较两次正式评测。开发试跑未计入。仍未通过的原因见下方失败分析。

</details>

<details>
<summary>本轮前选定的 6 道复测题</summary>

上次全量失败 15 题。早期复核把 7 题列为疑似判据差异，另有 2 题在开发期曾通过。其余 6 题作为固定复测组。即使新录像显示判据差异，也不更换题目。

上次全量通过 0/6（0.0%）。本次通过 3/6（50.0%）。只列事先选定的回合，不能代表整套成绩。

| 视频 | 任务 | 上次 | 本次 | 增减秒 | 增减万 Token |
| --- | --- | --- | --- | --- | --- |
| `015` | 双手同时拿起扫码器和物品，完成扫码 | 失败 | 执行未完成 | -25.9 | -4.2 |
| `028` | 提起瓶子并让瓶口朝上 | 失败 | 通过 | -0.2 | -3.6 |
| `030` | 把小桶里的球倒进大桶 | 失败 | 疑似判据差异 | -51.2 | -5.9 |
| `040` | 把 A 放到 B 右侧 | 失败 | 语义待定 | +27.9 | +10.2 |
| `042` | 把容器放到盘子上 | 失败 | 通过 | -42.5 | -16.3 |
| `050` | 把瓶子放进桌子左侧垃圾桶 | 失败 | 通过 | -0.6 | +6.9 |

增减为本次减上次。通过以外均按原生失败计，分类待人工复核。

</details>

<details>
<summary>哪些回合耗时或 Token 增加</summary>

列出开销增加的回合中 Token 增量最大的三题，以及时间增量最大的一题。末两列为本次减上次。

| 视频 | 判定 | 推理请求 | 图像 | 秒 | 万 Token |
| --- | --- | --- | --- | --- | --- |
| `041` | 仍未通过 | 31 → 41 | 19 → 22 | +33.8 | +17.6 |
| `022` | 同为成功 | 11 → 22 | 5 → 13 | +45.9 | +13.5 |
| `027` | 转为失败 | 26 → 33 | 18 → 24 | +36.8 | +13.3 |

两版都通过的 31 个相同初态中，9 个同时缩短用时、减少 Token。每题按本次减上次计算，差值中位数为 +3.9 秒、+14,688 Token。下表是每题均值。

| 指标 | 上次 | 本次 | 变化 |
| --- | --- | --- | --- |
| 模型请求 | 21.4 | 20.2 | -1.2 |
| 程序请求 | 0.4 | 0.7 | +0.3 |
| 控制步 | 54.9 | 53.9 | -1.1 |
| 工具处理秒数 | 27.0 | 25.6 | -1.5 |
| 其余会话秒数 | 72.7 | 74.9 | +2.2 |
| 环境等开销（秒） | 41.9 | 41.3 | -0.6 |
| 缓存命中输入 | 230,195 | 224,720 | -5,475 |
| 未命中输入 | 13,611 | 12,567 | -1,044 |
| 输出 | 1,101 | 1,085 | -16 |

模型请求按用量记录统计。其余会话时间包含推理、传输与等待，无法从记录中单独拆出网络延迟。缓存命中的输入仍计入总 Token。

按相同范围比较，`022` 的 Token 增量最大（+135,375）。其中缓存命中输入 +132,468，未命中输入 +2,337，输出 +570。推理请求 11 → 22 次。

本套共调用 `preview` 71 次。最多的是 `030`，29 次内部操作中有 5 次预检。预检不移动机器人，仍会增加模型交互和上下文。

共发出 1,133 次推理请求，收到 1,027 份外层回执，执行 1,087 项内部操作。推理请求按服务返回的用量增量统计。工具回执含首帧，单份回执可对应多项操作。输入中有 95.0% 命中缓存。

</details>

## 失败分析

| 视频 | 初步分类 | 观察结果 | 人工复核 |
| --- | --- | --- | --- |
| `007` | 判据差异 | 两鞋均已入盒，前后位置与判据指定的鞋位相反 | 待复核 |
| `009` | 执行未完成 | 交接时短暂接触，松开后话筒掉回桌面 | 待复核 |
| `010` | 执行未完成 | 杯柄没有挂稳，松爪后杯子从挂钩旁掉落 | 待复核 |
| `013` | 判据差异 | 物品已入篮，篮子移开后放回桌上，终局要求仍悬空 | 待复核 |
| `015` | 执行未完成 | 双臂已分别抓起物体和扫描器，扫描方向偏离目标 | 待复核 |
| `020` | 判据差异 | 两碗已叠稳，右夹爪开度未达附加要求 | 待复核 |
| `026` | 判据差异 | 屏幕已打开，机械臂撤离后超出判据规定的距离 | 待复核 |
| `027` | 执行未完成 | 微波炉门只打开一条缝，随后重新合上 | 待复核 |
| `029` | 判据差异 | 锤头已击中方块，放回锤子后终局不再接触 | 待复核 |
| `030` | 判据差异 | 球已倒入大桶，放回小桶后不再满足高度要求 | 待复核 |
| `038` | 判据差异 | 订书机已放在彩色垫上，朝向未达到判据要求 | 待复核 |
| `040` | 语义待定 | 两物体已对齐，左右关系与判据相反 | 待复核 |
| `041` | 执行未完成 | 第一次放面包时篮子翻滚，最终只装进一块 | 待复核 |
| `049` | 判据差异 | 鞋已放在蓝色垫子上，鞋尖方向与判据不符 | 待复核 |

展开编号可查指令原文、失败依据和录像时间。分类只供复核，不改分。判据持续时间按每秒 250 个物理步换算。录像时间用于找画面，评测耗时取实际运行时间。

<details><summary>007 · 把两只鞋鞋尖朝左放入鞋盒</summary>

> use both arms to pick up the two shoes on the table and put them in the shoebox, with the shoe tip pointing to the left

两臂各拿一只鞋，先后放入盒内并松爪。离线逐步重放确认，两只鞋的朝向、高度和松爪均合格，各自落在另一只鞋的指定区域。原句要求鞋尖朝左，未指定谁放前排。镜头正对机器人，画面左右与机器人视角相反。

**复核重点**　沿两只鞋从桌面到入盒的轨迹，核对先后放入的鞋分别落在哪一排。

录像　初态 00:00.000 · 第二只鞋入盒 00:44.400 · 终局 00:56.320

</details>

<details><summary>009 · 把麦克风从一只手递给另一只手</summary>

> Use one arm to grasp the microphone on the table and handover it to the other arm

一臂拿起话筒并把手柄送到另一臂。第 83 个控制步中，离线重放有连续 17 个物理步满足判据，约 0.068 秒。交出方松爪后，接收方没有稳住话筒。结束时两个夹爪都没接触话筒。

**复核重点**　逐帧看交出方松爪的瞬间，随后检查话筒是否仍留在接收方手中。

独立回放在第 83 步短暂达标，录像对应 01:05.200–01:05.240。终局未通过。

录像　初态 00:00.000 · 中途达标 01:05.200 · 终局 01:07.120

</details>

<details><summary>010 · 左手转杯放到桌中，右手挂杯</summary>

> Use left arm to pick the mug on the table, rotate the mug and put the mug down in the middle of the table, use the right arm to pick the mug and hang it onto the rack.

第一臂调整杯子后，第二臂拿起杯子并送至挂架。离线回放中，松爪前后有 23 个物理步满足判据，约 0.092 秒。杯子随即落下，结束时杯柄没有留在挂钩上，位置和高度都不合格。

**复核重点**　逐帧看松爪前后的杯柄，沿下落方向确认杯子最终位置。

独立回放在第 99–100 步短暂达标，录像对应 01:06.360–01:06.400。终局未通过。

录像　初态 00:00.000 · 中途达标 01:06.360 · 终局 01:11.720

</details>

<details><summary>013 · 一手把物体放入篮子，另一手稍移篮子</summary>

> use one arm to grab the target object and put it in the basket, then use the other arm to grab the basket, and finally move the basket slightly away

一臂把物品放入篮中，另一臂抓住篮子移开。离线重放在第 78 至 85 个控制步间连续约 3.86 秒满足判据。松爪后物品仍在篮内，篮子只比初始位置高 1.08 毫米。终局要求高出 20 毫米以上，且判定物品仍接触桌面。指令只要求把篮子稍微移开。

**复核重点**　对比起点、搬动中和落桌后的篮子位置，确认物品有没有离开篮子。

独立回放在第 78–85 步短暂达标，录像对应 00:54.080–00:57.920。终局未通过。

录像　初态 00:00.000 · 中途达标 00:56.000 · 终局 01:07.880

</details>

<details><summary>015 · 双手同时拿起扫码器和物品，完成扫码</summary>

> simultaneously pick up the scanner and the object with separate arms, then scan the object

两爪都已闭合，目标在扫描器前方，沿扫描方向的距离约 23 毫米。回放显示末帧横向最大偏差约 76 毫米，超过判据要求的 25 毫米。中间没有检测到同时满足全部对准条件的时刻。

**复核重点**　对比两物体相向移动和接近后的画面，留意扫描头的朝向。

录像　初态 00:00.000 · 过程 00:30.400 · 终局 00:40.560

</details>

<details><summary>020 · 叠两个碗</summary>

> stack the two bowls on top of each other

一只碗放到另一只碗内，双臂撤离后仍保持叠放。独立回放显示两碗中心沿两个水平轴相差 6.55 和 3.05 毫米，对齐与高度都通过，只有右夹爪开度未超过 80%。指令仅要求把两个碗叠起来。

**复核重点**　看上层碗放稳后两只手是否离开，再对比两侧夹爪的开度。

录像　初态 00:00.000 · 上层碗落稳 00:38.280 · 终局 00:40.960

</details>

<details><summary>026 · 打开笔记本电脑</summary>

> use one arm to open the laptop

机械臂抬起屏幕后松开。离线回放在第 19 至 22 个控制步间满足判据。结束时屏幕仍打开到铰链行程的 80.33%，超过 40% 要求，但夹爪末端已离指定点 246.56 毫米。判据要求小于 100 毫米，指令未要求手臂留在屏幕旁。

**复核重点**　将开盖时与手撤离后的屏幕角度并排比较，确认屏幕保持打开。

独立回放在第 19–22 步短暂达标，录像对应 00:14.120–00:16.120。终局未通过。

录像　初态 00:00.000 · 中途达标 00:15.120 · 终局 00:20.960

</details>

<details><summary>027 · 打开微波炉门</summary>

> Use one arm to open the microwave.

单臂多次靠近门沿并尝试拉开，门短暂出现缝隙，夹爪移开后又合上。独立回放逐步检查，开度从未达到 60% 的判定线，终局接近零。

**复核重点**　看机身远侧的黑色门缝，比较夹爪接近时和离开后门的位置。

录像　初态 00:00.000 · 门缝出现 00:34.080 · 终局 00:50.680

</details>

<details><summary>029 · 用锤子敲击积木</summary>

> there is a hammer and a block on the table, use the arm to &lt;grab the hammer&gt; and &lt;beat the block&gt;

机械臂拿起锤子，落在红色方块上，随后将锤子放回桌面。独立回放在第 34 至 38 个控制步内确认锤头对齐并接触方块，持续约 2.16 秒。判据要求终局仍对齐且接触，指令只要求拿起并敲击。

**复核重点**　看锤头落到红色方块的瞬间，再确认锤子何时离开方块。

独立回放在第 34–38 步短暂达标，录像对应 00:22.920–00:25.040。终局未通过。

录像　初态 00:00.000 · 中途达标 00:23.960 · 终局 00:43.040

</details>

<details><summary>030 · 把小桶里的球倒进大桶</summary>

> Grab the small bin and pour the balls into the big bin

右臂将小桶移到大桶上方倾倒后放回桌面。离线回放在第 45 至 46 步内短暂达标，末帧 5 个球都在判定要求的高度范围。小桶放回后低于判定线约 259 毫米，指令未要求一直举着小桶。

**复核重点**　对比倾倒时和小桶放回桌面后的两帧，复核球的位置及小桶高度。

独立回放在第 45–46 步短暂达标，录像对应 00:33.160–00:34.240。终局未通过。

录像　初态 00:00.000 · 中途达标 00:33.680 · 终局 00:57.040

</details>

<details><summary>038 · 把订书机放到色垫上</summary>

> use appropriate arm to move the stapler to a colored mat

订书机移到黄色垫上，松爪后保持不动。离线回放显示水平位置误差为 0.18 和 3.31 毫米，高度和双爪开度也通过。只有朝向未通过，姿态四元数各分量取绝对值后极差约为 0.040，要求小于 0.020。指令没有指定朝向。

**复核重点**　看夹爪松开后订书机与垫子的相对位置和长边方向。

录像　初态 00:00.000 · 松爪后 00:18.440 · 终局 00:21.240

</details>

<details><summary>040 · 把 A 放到 B 右侧</summary>

> use appropriate arm to place object A on the right of object B

原句只写 A 和 B，没指明哪个物体是 A，也没指定观察方向。机械臂把圆形物体从主视图右侧移到长方形物体左侧。末帧间距和对齐均合格，但按评分坐标，横向差为负 116 毫米，不满足右侧要求。

**复核重点**　对比首尾两帧，复核 A、B 的指代和左右所采用的观察方向。

录像　初态 00:00.000 · 过程 00:25.120 · 终局 00:40.160

</details>

<details><summary>041 · 把所有面包放入篮子</summary>

> place every bread on the table into the basket, using the available arm or arms

两臂各取一块面包。第一次往篮子里放时，篮子翻倒并滚到桌子前方，先放的面包掉到桌下。篮子停稳后，另一块被放了进去。离线回放确认最终只有一块在篮内。

**复核重点**　看第一次松爪前后篮子的翻转和面包去向，最后数清篮内面包。

录像　初态 00:00.000 · 篮子翻倒 00:26.080 · 终局 01:03.360

</details>

<details><summary>049 · 把鞋放到垫子上</summary>

> use one arm to grab the shoe from the table and place it on the mat

机械臂将鞋放在蓝色垫上，松爪后鞋保持直立。离线回放确认鞋中心沿水平两轴只偏 4.86 和 6.76 毫米，双爪开度也通过。唯一未过的是朝向，任务原句没有指定鞋尖方向。

**复核重点**　观察末帧鞋底与垫子的相对位置，再看鞋尖方向是否属于指令要求。

录像　初态 00:00.000 · 放到垫上 00:25.520 · 终局 00:31.200

</details>

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-28。训练、输入和采样方式有差异，仅供参考。

<details>
<summary>按任务类型比较成功率</summary>

用[官方逐题数据](https://robotwin-platform.github.io/data/robotwin_leaderboard.json)按任务名核对 Clean 成绩，再按 Roz 的六组动作分类取平均。榜单每题 100 回合，Roz 每题 1 回合。

| 类型 | 上次全量 | 本次 | π0.5 | X-VLA | Noe-0-Preview |
| --- | --- | --- | --- | --- | --- |
| 抓取抬升 | 4/4（100.0%） | 4/4（100.0%） | 83.8% | 71.8% | 98.8% |
| 协作与交接 | 6/11（54.5%） | 6/11（54.5%） | 56.2% | 67.7% | 90.3% |
| 排列与堆叠 | 5/6（83.3%） | 5/6（83.3%） | 76.7% | 38.5% | 92.5% |
| 按压与开合 | 5/6（83.3%） | 4/6（66.7%） | 67.7% | 69.5% | 88.8% |
| 姿态与工具 | 5/7（71.4%） | 5/7（71.4%） | 89.4% | 85.7% | 97.9% |
| 移动与放置 | 10/16（62.5%） | 12/16（75.0%） | 68.0% | 69.9% | 97.1% |

</details>

**使用工具和程序的智能体**　[PyRUA-Lean 表 2、3](https://arxiv.org/html/2610.01939v1)用 GPT-6 Astra high 测了 50 题，每题 5 个种子。下表是 250 回合的成功率。

| 允许的能力 | RPent 工具调用 | PyRUA-Lean 程序 |
|---|---:|---:|
| LingBot-VLA 和操作指南 | 60.0% | 69.2% |
| 去掉这两项 | 60.4% | 66.4% |

[开源实现](https://github.com/DAGroup-PKU/PyRUA-Lean)的论文仅在双方都成功的回合比较输入 Token。Roz 同时开放工具和受限程序，每题一次，用量含失败回合和输出 Token。

**模仿学习和 VLA**　[官方榜单](https://robotwin-platform.github.io/leaderboard.html)的 [2026-12-02 数据](https://robotwin-platform.github.io/data/robotwin_leaderboard.json)。每题 50 条 Clean 示范。50 题在两种场景下各测 100 次。下列方法均未标记需要深度输入，Roz 使用头部 RGB-D，只测 Clean。

| 方法 | 训练 | Clean | Randomized |
|---|---|---:|---:|
| ACT | 每题微调 | 29.74% | 1.74% |
| DP | 每题微调 | 28.04% | 0.64% |
| RDT | 每题微调 | 34.50% | 13.72% |
| π0 | 每题微调 | 46.42% | 16.34% |
| π0.5 | 多任务联合 | 70.66% | 46.00% |
| [X-VLA](https://github.com/2toinf/X-VLA) | 多任务联合 | 67.96% | 20.95% |
| GigaBrain-0.7 | 多任务联合 | 66.80% | 67.92% |
| Noe-0-Preview | 多任务联合 | 94.30% | 87.44% |

[RoboTwin 2.0（ICML 2026）](https://github.com/RoboTwin-Platform/RoboTwin)的[论文表 6](https://arxiv.org/html/2506.18088v1)另列 13 题抽样结果，Easy 下 ACT 为 9.4%、DP 为 35.1%、RDT 为 47.8%、π₀ 为 64.9%。

## 复现

从[本轮代码](https://github.com/AlvinAi96/Roz/tree/c198b6467029bb5d774f4a20c0d05ce03d42e5d9)运行，保持 `gpt-6.3-astra`、`medium`、`hybrid` 和默认信息权限。

按[安装说明](../../scripts/robotwin/README.md)启动 SAM 3，在 RoboTwin 工作目录执行。按[清单](../../configs/robotwin/tasks.json)替换题名和输出目录。

```bash
export ROZ_POLICY_MODE=hybrid
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$WORK/example" --seed 2
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$WORK/example" --video-dir "$WORK/review"
```
