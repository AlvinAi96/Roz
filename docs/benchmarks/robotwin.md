# RoboTwin

[实验总览](README.md) · [环境与运行](../../scripts/robotwin/README.md) · [基准实现](../../src/roz/benchmarks/robotwin/README.md)

**通过 35/50（70.0%）**。耗时中位数 151.4 秒，平均每回合 282,778 Token，估价 0.272 美元。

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
- **上限**　模型会话 480 秒，外层请求和内部操作各 32 次，控制步上限沿用各题配置。
- **判分**　模型结束或步数用尽后，宿主读取[原生判定](../../src/roz/benchmarks/robotwin/backend.py)。闹钟、铃和订书机另记瞬时触发，策略看不到此记录。

训练条件、场景覆盖和样本量与榜单不同。一次成功无法估计随机场景成功率，结果仅供参考。

[任务清单](../../configs/robotwin/tasks.json) · [预算与初态](../../configs/robotwin/run.json) · [允许的工具](../../configs/robotwin/tools.json)

## 结果汇总

| 任务类型 | 任务指令（本组首题） | 首题视频 | 成功 | 人工复核 |
| --- | --- | --- | --- | --- |
| 抓取抬升 | 双手抓住滚筒 | `001` | 4/4（100.0%） | 待复核 4 例 |
| 协作与交接 | 同时拿起汉堡和薯条并放上托盘 | `005` | 6/11（54.5%） | 待复核 11 例 |
| 排列与堆叠 | 按红绿蓝顺序从左到右排列积木 | `016` | 5/6（83.3%） | 待复核 6 例 |
| 按压与开合 | 按闹钟顶部按钮 | `022` | 5/6（83.3%） | 待复核 6 例 |
| 姿态与工具 | 提起瓶子并让瓶口朝上 | `028` | 5/7（71.4%） | 待复核 7 例 |
| 移动与放置 | 把罐子移到锅旁 | `035` | 10/16（62.5%） | 待复核 16 例 |

**同题对照**　与[最早全量](README.md#与最早全量记录对照)的 50 个相同初态相比，通过数 40 → 35，平均运行时间 -9.5%，平均 Token -48.8%。运行时间按两版都有的内部计时统计。两版都通过的 33 题中，20 题同时更快、更省 Token。

旧版会在仿真器首次报成功时结束。7 道转为失败的题中，013 移篮、026 开电脑和 041 收面包曾短暂达标。前两题是放回篮子或撤手后失分，第三题有面包掉出。三题均按终局记失败。

## 逐题结果

视频编号对应私有复核包内的同名基准和三位编号。中文指令为简写。英文原文、题名和种子见下方明细。共跳过 3 个初始化不稳定的种子。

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
| 协作与交接 | 2 | 左手转杯放到桌中，右手挂杯 | `010` | 通过 | 待复核 |
| 协作与交接 | 2 | 一手端锅，另一手放面包 | `011` | 通过 | 待复核 |
| 协作与交接 | 2 | 一手把罐子放进篮子，另一手提篮 | `012` | 失败 | 待复核 |
| 协作与交接 | 2 | 一手把物体放入篮子，另一手稍移篮子 | `013` | 失败 | 待复核 |
| 协作与交接 | 2 | 一手持物，另一手拉开抽屉再放入 | `014` | 通过 | 待复核 |
| 协作与交接 | 2 | 双手同时拿起扫码器和物品，完成扫码 | `015` | 失败 | 待复核 |
| 排列与堆叠 | 2 | 按红绿蓝顺序从左到右排列积木 | `016` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央从左到右按大小降序排积木 | `017` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央把绿块叠在红块上 | `018` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 在桌中央从下到上叠红、绿、蓝积木 | `019` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 叠两个碗 | `020` | 通过 | 待复核 |
| 排列与堆叠 | 2 | 叠三个碗 | `021` | 失败 | 待复核 |
| 按压与开合 | 2 | 按闹钟顶部按钮 | `022` | 通过 | 待复核 |
| 按压与开合 | 2 | 按铃 | `023` | 通过 | 待复核 |
| 按压与开合 | 2 | 按压订书机 | `024` | 通过 | 待复核 |
| 按压与开合 | 2 | 按开关 | `025` | 通过 | 待复核 |
| 按压与开合 | 2 | 打开笔记本电脑 | `026` | 失败 | 待复核 |
| 按压与开合 | 2 | 打开微波炉门 | `027` | 通过 | 待复核 |
| 姿态与工具 | 2 | 提起瓶子并让瓶口朝上 | `028` | 失败 | 待复核 |
| 姿态与工具 | 2 | 用锤子敲击积木 | `029` | 通过 | 待复核 |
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
| 移动与放置 | 2 | 把容器放到盘子上 | `042` | 失败 | 待复核 |
| 移动与放置 | 2 | 把空杯放到杯垫上 | `043` | 通过 | 待复核 |
| 移动与放置 | 2 | 把风扇朝向机器人放到色垫上 | `044` | 通过 | 待复核 |
| 移动与放置 | 2 | 把鼠标放到色垫上 | `045` | 通过 | 待复核 |
| 移动与放置 | 2 | 把物品放到秤上 | `046` | 通过 | 待复核 |
| 移动与放置 | 2 | 把物品放到支架上 | `047` | 通过 | 待复核 |
| 移动与放置 | 2 | 把手机放到手机架上 | `048` | 通过 | 待复核 |
| 移动与放置 | 2 | 把鞋放到垫子上 | `049` | 失败 | 待复核 |
| 移动与放置 | 2 | 把瓶子放进桌子左侧垃圾桶 | `050` | 失败 | 待复核 |

<details><summary>查看任务名、初态和指令原文</summary>



| 视频 | 任务名 | 实际种子 | 任务指令 |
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

<details><summary>查看每题耗时、Token 和估价</summary>

时间含启动和模型等待。费用按请求用量估算。

| 视频 | 秒 | Token | 模型请求 | 回传图像 | 估价 $ |
| --- | --- | --- | --- | --- | --- |
| `001` | 100.1 | 104,923 | 11 | 7 | 0.147 |
| `002` | 136.2 | 214,756 | 20 | 9 | 0.236 |
| `003` | 104.9 | 114,976 | 12 | 6 | 0.156 |
| `004` | 114.2 | 130,442 | 13 | 6 | 0.170 |
| `005` | 160.1 | 272,656 | 24 | 13 | 0.268 |
| `006` | 150.6 | 231,716 | 21 | 16 | 0.243 |
| `007` | 193.1 | 367,200 | 29 | 18 | 0.345 |
| `008` | 169.3 | 283,374 | 25 | 14 | 0.274 |
| `009` | 188.4 | 430,065 | 34 | 19 | 0.357 |
| `010` | 209.8 | 453,836 | 31 | 19 | 0.415 |
| `011` | 173.7 | 348,429 | 29 | 14 | 0.317 |
| `012` | 195.5 | 459,901 | 36 | 21 | 0.379 |
| `013` | 169.3 | 370,987 | 30 | 19 | 0.327 |
| `014` | 245.5 | 477,187 | 35 | 21 | 0.403 |
| `015` | 201.9 | 376,003 | 30 | 14 | 0.363 |
| `016` | 199.3 | 521,581 | 41 | 21 | 0.414 |
| `017` | 175.5 | 348,959 | 29 | 18 | 0.318 |
| `018` | 149.8 | 279,484 | 24 | 16 | 0.250 |
| `019` | 184.8 | 414,382 | 33 | 21 | 0.362 |
| `020` | 177.7 | 452,029 | 38 | 15 | 0.364 |
| `021` | 180.1 | 380,009 | 30 | 20 | 0.345 |
| `022` | 93.0 | 110,102 | 11 | 5 | 0.158 |
| `023` | 134.3 | 242,219 | 23 | 12 | 0.241 |
| `024` | 177.8 | 394,436 | 32 | 22 | 0.315 |
| `025` | 91.7 | 84,192 | 9 | 5 | 0.132 |
| `026` | 117.3 | 164,807 | 16 | 9 | 0.161 |
| `027` | 152.3 | 307,476 | 26 | 18 | 0.289 |
| `028` | 138.2 | 224,574 | 21 | 12 | 0.228 |
| `029` | 180.7 | 414,660 | 33 | 15 | 0.358 |
| `030` | 255.7 | 496,920 | 36 | 19 | 0.439 |
| `031` | 168.7 | 303,662 | 26 | 14 | 0.293 |
| `032` | 103.4 | 112,415 | 12 | 7 | 0.148 |
| `033` | 103.5 | 129,866 | 13 | 8 | 0.178 |
| `034` | 120.2 | 200,376 | 19 | 10 | 0.216 |
| `035` | 124.2 | 187,972 | 18 | 11 | 0.206 |
| `036` | 110.7 | 156,125 | 16 | 7 | 0.178 |
| `037` | 118.0 | 167,231 | 16 | 8 | 0.192 |
| `038` | 108.6 | 169,590 | 17 | 8 | 0.185 |
| `039` | 109.1 | 140,394 | 14 | 8 | 0.172 |
| `040` | 138.1 | 236,665 | 22 | 10 | 0.244 |
| `041` | 188.9 | 386,962 | 31 | 19 | 0.341 |
| `042` | 154.2 | 300,008 | 25 | 14 | 0.295 |
| `043` | 112.5 | 158,487 | 15 | 8 | 0.188 |
| `044` | 145.0 | 241,040 | 21 | 12 | 0.258 |
| `045` | 138.1 | 271,686 | 24 | 14 | 0.264 |
| `046` | 165.2 | 377,273 | 30 | 21 | 0.335 |
| `047` | 112.0 | 164,237 | 16 | 11 | 0.188 |
| `048` | 199.7 | 407,558 | 31 | 16 | 0.373 |
| `049` | 137.8 | 205,353 | 19 | 11 | 0.221 |
| `050` | 209.3 | 349,715 | 28 | 18 | 0.339 |

</details>

## 失败分析

与[最早全量记录](README.md#与最早全量记录对照)按题目和种子对照。下列数字为本次视频编号。

- 上次通过、本次失败的回合有 `009`、`012`、`013`、`021`、`026`、`041`、`042`。
- 两次都失败的回合有 `007`、`015`、`028`、`030`、`038`、`040`、`049`、`050`。
- 上次失败、本次通过的回合有 `014`、`034`。

| 视频 | 初步分类 | 观察结果 | 人工复核 |
| --- | --- | --- | --- |
| `007` | 判据差异 | 鞋尖朝左，左右鞋与判据指定的槽位相反 | 待复核 |
| `009` | 判据差异 | 交接完成，高度离判据还差 1.4 厘米 | 待复核 |
| `012` | 判据差异 | 罐子进篮并提起，中心间距超出容差 | 待复核 |
| `013` | 判据差异 | 篮子已挪动，放回桌面后未通过 | 待复核 |
| `015` | 语义待定 | 扫描器朝向正确，距离仍偏远 | 待复核 |
| `021` | 执行未完成 | 第三只碗下降时，已经叠好的两只散开 | 待复核 |
| `026` | 判据差异 | 屏幕已打开，撤手后距离超限 | 待复核 |
| `028` | 语义待定 | 瓶子已竖起，最后停在判定区域外 | 待复核 |
| `030` | 执行未完成 | 小桶倾斜后没有倒净 | 待复核 |
| `038` | 判据差异 | 订书机放上了垫子，朝向超出容差 | 待复核 |
| `040` | 语义待定 | A、B 指代不明，摆放顺序与判据相反 | 待复核 |
| `041` | 执行未完成 | 放入第二块面包后两块都移位，最后只捡回一块 | 待复核 |
| `042` | 语义待定 | 容器倒扣在盘中，高度未达标 | 待复核 |
| `049` | 判据差异 | 鞋放到垫子上，鞋头方向与判据不符 | 待复核 |
| `050` | 执行未完成 | 两瓶入桶，第三瓶倒下后滚出了视野 | 待复核 |

展开编号可查指令原文、失败依据和录像时间。分类只供复核，不改分。

<details><summary>007 · 把两只鞋鞋尖朝左放入鞋盒</summary>

> use both arms to pick up the two shoes on the table and put them in the shoebox, with the shoe tip pointing to the left

两只鞋都放进了盒子，朝向、高度和松爪均通过。重放 91 步后，左右鞋各自偏离目标位置约 8 厘米，都落在另一只鞋的目标区。指令只要求鞋头朝左，判据还区分左右鞋的位置。

**复核重点**　两鞋都进盒、鞋尖向左即可吗？对照机器人视角，留意回放左右。

录像　过程 00:28.360 · 终局 00:56.720

</details>

<details><summary>009 · 把麦克风从一只手递给另一只手</summary>

> Use one arm to grasp the microphone on the table and handover it to the other arm

接收手握住麦克风，交出手松开，接触与交接位置均通过。重放 77 步后，麦克风判定点离要求高度还差约 1.4 厘米。指令没有写明高度要求。

**复核重点**　移交后是否只有接收手持有麦克风？

录像　过程 00:33.560 · 过程 00:47.000 · 终局 00:53.720

</details>

<details><summary>012 · 一手把罐子放进篮子，另一手提篮</summary>

> use one arm to pick up the can, put it into the basket, and use another arm to lift the basket

录像中罐子进入篮内，另一条手臂提起了篮子。原动作回放确认篮子直立、罐子离桌且接触篮子。唯一未通过的是两者中心在三个坐标轴上的绝对差之和，实测 19.17 厘米，判据要求小于 15 厘米。

**复核重点**　罐子是否留在篮内，另一只手是否提起了篮子？

录像　过程 00:45.520 · 终局 01:00.680

</details>

<details><summary>013 · 一手把物体放入篮子，另一手稍移篮子</summary>

> use one arm to grab the target object and put it in the basket, then use the other arm to grab the basket, and finally move the basket slightly away

指令要求把篮子稍稍移开。模型移动后将篮子放下，末帧篮子仅比初始高 1.08 毫米。原生判定要求仍抬起超过 2 厘米，还检测到物体与桌面接触。

**复核重点**　从初始帧看篮子是否稍微移开。指令未要求收尾时继续悬空。

独立回放在第 68–73 步内短暂达标，录像对应 00:50.280–00:52.680。终局未通过。

录像　初态 00:00.000 · 中途达标 00:51.480 · 终局 00:56.440

</details>

<details><summary>015 · 双手同时拿起扫码器和物品，完成扫码</summary>

> simultaneously pick up the scanner and the object with separate arms, then scan the object

两手都夹住了对应物体。末次图像量得的间距为 6.37 厘米，回放时评分器按扫描器功能点与物体中心计算，沿扫描方向相距 9.63 厘米，要求小于 7 厘米。两种距离的测量基准不同。

**复核重点**　需判断两物是否真正扫过。仅凭接近和朝向不能确认扫描结果。

录像　过程 00:30.480 · 终局 00:48.760

</details>

<details><summary>021 · 叠三个碗</summary>

> stack the three bowls on top of each other

第 24 次操作还没松爪，下面两只碗就散开了。独立回放中，第 70 到 71 步左臂末端下降约 23 毫米，底碗移了约 58 厘米。另从第 70 步保持原指令三步，下面两只碗未见移动。故障发生在下放时，具体接触原因待查。

**复核重点**　第三只碗下降时留意下面两只。它们在松爪前就已散开。

录像　过程 00:32.120 · 过程 00:44.960 · 终局 00:51.400

</details>

<details><summary>026 · 打开笔记本电脑</summary>

> use one arm to open the laptop

屏幕打开到铰链行程约 75%，通过开度检查。机械臂随后撤离，末端离指定接触点约 25.1 厘米，判据要求小于 10 厘米。指令只说用一条手臂打开电脑。

**复核重点**　撤手后屏幕是否仍然打开？指令没有要求手留在屏幕旁。

独立回放在第 21–26 步内短暂达标，录像对应 00:14.400–00:17.160。终局未通过。

录像　初态 00:00.000 · 中途达标 00:15.760 · 终局 00:21.920

</details>

<details><summary>028 · 提起瓶子并让瓶口朝上</summary>

> Pick up the bottle on the table head-up with the correct arm

右臂夹起瓶子并把瓶盖转向上方。终局高度通过，横向位置未到达判据按初始朝向指定的一侧，距离边界仍差约 25.5 厘米。

**复核重点**　瓶口朝上了。请核对指令中的“正确手臂”能否从初态唯一确定。

录像　初态 00:00.000 · 过程 00:27.960 · 终局 00:44.720

</details>

<details><summary>030 · 把小桶里的球倒进大桶</summary>

> Grab the small bin and pour the balls into the big bin

模型将小桶移向大桶后倾斜，看到仍有球留在小桶，最后把小桶放回桌上。回放显示小桶已低于终局高度要求，5 个球均未落在大桶要求的高度范围。

**复核重点**　查看倾倒时小桶里剩下的球，及最后大桶中的球。

录像　过程 00:40.880 · 过程 01:01.320 · 终局 01:21.760

</details>

<details><summary>038 · 把订书机放到色垫上</summary>

> use appropriate arm to move the stapler to a colored mat

蓝色订书机已放到黄色垫子上。回放时三个方向的位置偏差均小于 3 毫米，双爪已张开。仅朝向未通过。姿态四元数各分量取绝对值后，最大值与最小值相差 0.0654，要求小于 0.02。

**复核重点**　核对订书机是否已落在彩色垫子上。指令没有指定朝向。

录像　初态 00:00.000 · 终局 00:21.440

</details>

<details><summary>040 · 把 A 放到 B 右侧</summary>

> use appropriate arm to place object A on the right of object B

指令没有说明 A 和 B 分别是什么。模型把圆形物体当作 A，放到了手机右侧。回放时判据所指的 A 在 B 左侧 11.86 厘米，前后对齐、间距和夹爪状态都合格。

**复核重点**　先看初态能否区分 A 和 B，再从机器人视角核对相对位置。

录像　初态 00:00.000 · 终局 00:34.040

</details>

<details><summary>041 · 把所有面包放入篮子</summary>

> place every bread on the table into the basket, using the available arm or arms

第二次松爪后曾短暂符合判据。第 60 步撤手时篮子移位，先放的面包随后掉到桌下。另从第 59 步原地保持三步，先放的面包也移动约 12 厘米。单靠延迟撤手未能保持稳定。

**复核重点**　篮子移位后漏了一块面包。对比中途两块都在篮内的画面。

独立回放在第 58–60 步内短暂达标，录像对应 00:36.160–00:36.720。终局未通过。

录像　中途达标 00:36.440 · 过程 00:42.080 · 终局 01:07.320

</details>

<details><summary>042 · 把容器放到盘子上</summary>

> place the container onto the plate

机械臂抓住杯柄后，容器翻转，最后倒扣在盘中。水平位置和松爪状态通过。回放测得容器与盘的参考点高度差为 13.70 厘米，判据要求小于 3 厘米。

**复核重点**　容器在盘中但倒扣。请判断这种姿态是否满足“放到盘上”。

录像　过程 00:16.000 · 终局 00:31.960

</details>

<details><summary>049 · 把鞋放到垫子上</summary>

> use one arm to grab the shoe from the table and place it on the mat

鞋中心沿两个轴只偏了 3.6 和 6.5 毫米，双爪已松开。原动作回放确认仅朝向未通过。任务指令要求把鞋放到垫子上，未指定鞋头方向。

**复核重点**　核对鞋是否已落在垫上。指令没有指定鞋头方向。

录像　初态 00:00.000 · 终局 00:30.600

</details>

<details><summary>050 · 把瓶子放进桌子左侧垃圾桶</summary>

> use arms to grab the bottles and put them into the dustbin to the left of the table

连续抓取时第三个瓶子被碰倒。模型报告只放入两瓶。重放 183 步后，三瓶中仅两瓶同时满足桶内位置和高度要求。

**复核重点**　跟踪第三只瓶子滚动后的位置。

录像　过程 00:24.880 · 过程 01:02.240 · 终局 01:39.560

</details>

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

协作与交接、移动与放置两组共 27 题，旧版通过 20 题，本轮 16 题。每题只测一次，50 题里一题就占 2 个百分点。

<details>
<summary>按相同的 50 个题名核对 Clean 成绩</summary>

旧版和本轮均用 Astra medium，同题同初态，信息权限和控制器有变化。将[官方逐题数据](https://robotwin-platform.github.io/data/robotwin_leaderboard.json)按上文六类重新分组，组内各题等权。分组由 Roz 定义。榜单每题 100 次，Roz 每题一次，输入和训练条件也不同。

| 分组 | 旧版 | 本轮 | π0.5 | X-VLA | Noe-0-Preview |
| --- | ---: | ---: | ---: | ---: | ---: |
| 抓取抬升 | 4/4 | 4/4（100.0%） | 83.8% | 71.8% | 98.8% |
| 协作与交接 | 8/11 | 6/11（54.5%） | 56.2% | 67.7% | 90.3% |
| 排列与堆叠 | 6/6 | 5/6（83.3%） | 76.7% | 38.5% | 92.5% |
| 按压与开合 | 6/6 | 5/6（83.3%） | 67.7% | 69.5% | 88.8% |
| 姿态与工具 | 4/7 | 5/7（71.4%） | 89.4% | 85.7% | 97.9% |
| 移动与放置 | 12/16 | 10/16（62.5%） | 68.0% | 69.9% | 97.1% |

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

按表 6 的 13 个题名筛选，本次通过 8/13（61.5%），每题仅一次。

## 复现

按[安装说明](../../scripts/robotwin/README.md)启动 SAM 3，在 RoboTwin 工作目录执行。按[清单](../../configs/robotwin/tasks.json)替换题名和输出目录。

```bash
export ROZ_POLICY_MODE=hybrid
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$WORK/example" --seed 2
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$WORK/example" --video-dir "$WORK/review"
```
