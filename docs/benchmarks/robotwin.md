# RoboTwin

[实验总览](README.md) · [逐题录像](#逐题结果) · [失败分析](#失败分析) · [同类项目](#同类项目) · [复现](#复现)

**环境判定 36/50（72.0%）**　·　[14 题待复核](#失败分析)

平均每回合 154.2 秒、276,040 Token，估价 0.262 美元。

模型为 `gpt-6.3-astra`，推理强度为 `medium`，混合使用工具调用和短程序。

## 基准介绍

两只机械臂按指令抓取、交接或摆放物品，例如一手提起篮子，另一手把物品放进去。

**基准官方介绍：**[项目](https://robotwin-platform.github.io/) · [源码](https://github.com/RoboTwin-Platform/RoboTwin) · [榜单](https://robotwin-platform.github.io/leaderboard)

| 项&#8288;目 | 说&#8288;明 |
| --- | --- |
| 硬件平台 | Aloha-AgileX 双臂，各带一个夹爪 |
| 仿真环境 | [RoboTwin 2.0](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5)，SAPIEN 3.0.0b1，`demo_clean` |
| 可用观测 | 头部 RGB-D 相机、标定、双臂关节和夹爪反馈 |
| 任务规模 | 50 项双臂任务。为方便查找，本页按动作分为六组 |

## 评测方法

**官方评测**　[官方榜单](https://robotwin-platform.github.io/leaderboard)每题提供 50 条 Clean 训练示范。在 Clean 场景中，每题测 100 次，共 5,000 回合。

**Roz 评测**　未用 RoboTwin 示范微调模型。50 题各跑 1 次，共 50 个 Clean 回合。

- **初态**　从种子 `2` 开始。仅当环境在动作执行前报告物体不稳定时，才按顺序尝试下一种子，最多检查 50 个。执行失败不换种子。
- **上限**　外层请求和内部操作各 32 次，控制步上限沿用各题配置，模型会话 480 秒。
- **判分**　模型结束或步数用尽后，宿主读取[原生判定](../../src/roz/benchmarks/robotwin/backend.py)。闹钟、铃和订书机另记瞬时触发，模型看不到判定记录。
- **运行**　2026 年 12 月 28 日 23:18 至 29 日 02:29（上海时间），50 题均为首次完整执行，无补测。

每题只测一个初态，结果仅供参考，不能据此推断在其他初态下的成功率。

[基准实现](../../src/roz/benchmarks/robotwin/README.md) · [任务清单](../../configs/robotwin/tasks.json) · [预算与初态](../../configs/robotwin/run.json) · [允许的工具](../../configs/robotwin/tools.json)

## 结果汇总

| 任&#8288;务&#8288;类&#8288;型 | 本&#8288;组&#8288;首&#8288;题&#8288;指&#8288;令 | 首&#8288;题&#8288;编&#8288;号 | 环&#8288;境&#8288;判&#8288;定 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- |
| 抓取抬升 | 双手抓住滚筒 | `001` | 4/4（100.0%） | 4 题成功¹ |
| 协作与交接 | 同时拿起汉堡和薯条并放上托盘 | `005` | 6/11（54.5%） | 6 题成功¹，5 题待复核 |
| 排列与堆叠 | 按红绿蓝顺序从左到右排列积木 | `016` | 5/6（83.3%） | 5 题成功¹，1 题待复核 |
| 按压与开合 | 按闹钟顶部按钮 | `022` | 4/6（66.7%） | 4 题成功¹，2 题待复核 |
| 姿态与工具 | 提起瓶子并让瓶口朝上 | `028` | 5/7（71.4%） | 5 题成功¹，2 题待复核 |
| 移动与放置 | 把罐子移到锅旁 | `035` | 12/16（75.0%） | 12 题成功¹，4 题待复核 |

**成功¹** 表示沿用环境原判，共 36 题。其余 [14 题](#失败分析)待人工复核。

## 逐题结果

点击「视频观看」列的 **MP4** 即可观看，无需登录飞书。镜头正对机器人，画面左右与机器人视角相反。

**1 倍速只回放仿真动作，不含模型推理等待。** 第 `001` 题录像长 19.6 秒，实际耗时 107.8 秒。

**种子**　49 题使用种子 `2`。只有 `030`「把小桶里的球倒进大桶」使用种子 `5`。

- **跳过 `2`、`3`、`4`**　初始化时[桶里的小球](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/dump_bin_bigbin.py#L44-L62)还未静止。机器人尚未开始执行，这三次不计分。
- **计入 `5`**　小球首次稳定，执行一次，环境判定失败。

| 类&#8288;型 | 种&#8288;子 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | --- |
| 抓取抬升 | 2 | 双手抓住滚筒 | `001` | 通过 | [MP4](https://my.feishu.cn/file/MP6CbYo2MogCfhxMD8icBanhnab) | 成功¹ |
| 抓取抬升 | 2 | 双手抬起锅 | `002` | 通过 | [MP4](https://my.feishu.cn/file/Ay2jbOEQRofRHwxQN2ZcrowKnre) | 成功¹ |
| 抓取抬升 | 2 | 两臂同时各拿一瓶 | `003` | 通过 | [MP4](https://my.feishu.cn/file/NGR6b5gFuokKxLxKCAecN1LSnEf) | 成功¹ |
| 抓取抬升 | 2 | 两臂同时拿起两种不同的瓶子 | `004` | 通过 | [MP4](https://my.feishu.cn/file/L7ogbCNIyovM8AxaDaWc6AU4nTb) | 成功¹ |
| 协作与交接 | 2 | 同时拿起汉堡和薯条并放上托盘 | `005` | 通过 | [MP4](https://my.feishu.cn/file/WTPcbsnvnoqYUjxmWrwcFd2XnRb) | 成功¹ |
| 协作与交接 | 2 | 双臂同时拿起两罐，放入塑料盒 | `006` | 通过 | [MP4](https://my.feishu.cn/file/DRNybx5AvopiFRxDrq2crOXJnWd) | 成功¹ |
| 协作与交接 | 2 | 把两只鞋鞋尖朝左放入鞋盒 | `007` | 失败 | [MP4](https://my.feishu.cn/file/OYAbbp3YKo9QPvxfz08cxlt7njh) | 待复核 |
| 协作与交接 | 2 | 左手抓红块，交给右手放到蓝垫 | `008` | 通过 | [MP4](https://my.feishu.cn/file/QKhWbocbbo2vQ6xvvMfcZbfAnUh) | 成功¹ |
| 协作与交接 | 2 | 把麦克风从一只手递给另一只手 | `009` | 失败 | [MP4](https://my.feishu.cn/file/ZPS7basxZotbzjxSKD3cH3EXnpd) | 待复核 |
| 协作与交接 | 2 | 左手转杯放到桌中，右手挂杯 | `010` | 失败 | [MP4](https://my.feishu.cn/file/EMIMbw8hjoCuFoxeMBvcHxxSnPf) | 待复核 |
| 协作与交接 | 2 | 一手端锅，另一手放面包 | `011` | 通过 | [MP4](https://my.feishu.cn/file/GQaebmEveoAoDLxNTUIcS9kvnpe) | 成功¹ |
| 协作与交接 | 2 | 一手把罐子放进篮子，另一手提篮 | `012` | 通过 | [MP4](https://my.feishu.cn/file/El1fbxXNSoy0o8xM1WKcgBM1nib) | 成功¹ |
| 协作与交接 | 2 | 一手把物体放入篮子，另一手稍移篮子 | `013` | 失败 | [MP4](https://my.feishu.cn/file/DpbFbzECro0SpbxeRxRcNTPZnmb) | 待复核 |
| 协作与交接 | 2 | 一手持物，另一手拉开抽屉再放入 | `014` | 通过 | [MP4](https://my.feishu.cn/file/G4cUb0u05obG6wx9qzIcp9qBnWf) | 成功¹ |
| 协作与交接 | 2 | 双手同时拿起扫码器和物品，完成扫码 | `015` | 失败 | [MP4](https://my.feishu.cn/file/M07Pb0MjNoSjQOx4HeUcI5aCnzc) | 待复核 |
| 排列与堆叠 | 2 | 按红绿蓝顺序从左到右排列积木 | `016` | 通过 | [MP4](https://my.feishu.cn/file/Mo3ebDCzAoB6amxeqBzcTW3enNh) | 成功¹ |
| 排列与堆叠 | 2 | 在桌中央从左到右按大小降序排积木 | `017` | 通过 | [MP4](https://my.feishu.cn/file/QMHrb45mUo5bLwxBYkEclKaenWc) | 成功¹ |
| 排列与堆叠 | 2 | 在桌中央把绿块叠在红块上 | `018` | 通过 | [MP4](https://my.feishu.cn/file/MzvabMN7xoyVGZxDtctcEnmmnCd) | 成功¹ |
| 排列与堆叠 | 2 | 在桌中央从下到上叠红、绿、蓝积木 | `019` | 通过 | [MP4](https://my.feishu.cn/file/ZXogbpMiToryNzxyHStcoLBYnnd) | 成功¹ |
| 排列与堆叠 | 2 | 叠两个碗 | `020` | 失败 | [MP4](https://my.feishu.cn/file/YpLjbv7wWoYnTSxLXKoc38SmnUc) | 待复核 |
| 排列与堆叠 | 2 | 叠三个碗 | `021` | 通过 | [MP4](https://my.feishu.cn/file/JEdTbakBLo1pljx0ATccxMuAnyS) | 成功¹ |
| 按压与开合 | 2 | 按闹钟顶部按钮 | `022` | 通过 | [MP4](https://my.feishu.cn/file/PYKhbvoqpoTC4dx1LMncPQTjntG) | 成功¹ |
| 按压与开合 | 2 | 按铃 | `023` | 通过 | [MP4](https://my.feishu.cn/file/GgS0bqphBouUF0xgg3yc5fAVnmd) | 成功¹ |
| 按压与开合 | 2 | 按压订书机 | `024` | 通过 | [MP4](https://my.feishu.cn/file/IlVIbAu9FoF991x0a3wcByJonPd) | 成功¹ |
| 按压与开合 | 2 | 按开关 | `025` | 通过 | [MP4](https://my.feishu.cn/file/BrbUby7j9oqulkxvZWLcrHdVnaf) | 成功¹ |
| 按压与开合 | 2 | 打开笔记本电脑 | `026` | 失败 | [MP4](https://my.feishu.cn/file/Lss8bJWQroZazoxuaUrcQs7knZb) | 待复核 |
| 按压与开合 | 2 | 打开微波炉门 | `027` | 失败 | [MP4](https://my.feishu.cn/file/K61qbuLSWol8mixd7ahcmJH7n8g) | 待复核 |
| 姿态与工具 | 2 | 提起瓶子并让瓶口朝上 | `028` | 通过 | [MP4](https://my.feishu.cn/file/FJZAb2UeHoKGOSxFxmAcfpVtnec) | 成功¹ |
| 姿态与工具 | 2 | 用锤子敲击积木 | `029` | 失败 | [MP4](https://my.feishu.cn/file/WUBlbKgDHoGnAtxhC95cR0VVncg) | 待复核 |
| 姿态与工具 | 5 | 把小桶里的球倒进大桶 | `030` | 失败 | [MP4](https://my.feishu.cn/file/SdP8beBf0oj6Tgx2UqfcitUDnYc) | 待复核 |
| 姿态与工具 | 2 | 将二维码转向机器人再放回桌上 | `031` | 通过 | [MP4](https://my.feishu.cn/file/FeMVbFWVIoJ1N3xzpOTcv5E4nWe) | 成功¹ |
| 姿态与工具 | 2 | 摇晃瓶子 | `032` | 通过 | [MP4](https://my.feishu.cn/file/NsWwbbC2roKjHJxJWmjcbGvRnKb) | 成功¹ |
| 姿态与工具 | 2 | 水平摇晃瓶子 | `033` | 通过 | [MP4](https://my.feishu.cn/file/In54b9nndooPi7xfu7ZcnAu8nLs) | 成功¹ |
| 姿态与工具 | 2 | 在指定色垫上盖章 | `034` | 通过 | [MP4](https://my.feishu.cn/file/V1tsb7Zo5okrETxNst7cLwTMnfd) | 成功¹ |
| 移动与放置 | 2 | 把罐子移到锅旁 | `035` | 通过 | [MP4](https://my.feishu.cn/file/VJhgbM4JWo48arxhZpDcykxCnlf) | 成功¹ |
| 移动与放置 | 2 | 把药瓶放到垫子上 | `036` | 通过 | [MP4](https://my.feishu.cn/file/Hk5gbSSXZoNOBExw0cmcRUDknKh) | 成功¹ |
| 移动与放置 | 2 | 把扑克牌移出桌面 | `037` | 通过 | [MP4](https://my.feishu.cn/file/PzXbbmVN1owZ5cxN2GQcN5PXncT) | 成功¹ |
| 移动与放置 | 2 | 把订书机放到色垫上 | `038` | 失败 | [MP4](https://my.feishu.cn/file/Yn9HbySKeoN9wMxcgltcrKLSnhd) | 待复核 |
| 移动与放置 | 2 | 把 A 放到 B 左侧 | `039` | 通过 | [MP4](https://my.feishu.cn/file/QKwxbNuwNoi9NBxG7AacmZovnoc) | 成功¹ |
| 移动与放置 | 2 | 把 A 放到 B 右侧 | `040` | 失败 | [MP4](https://my.feishu.cn/file/VdYQbSMgDolEs2xKVEZcm3tanxe) | 待复核 |
| 移动与放置 | 2 | 把所有面包放入篮子 | `041` | 失败 | [MP4](https://my.feishu.cn/file/HpAmbcIhpoQLFDxRIsEcLOFxnPh) | 待复核 |
| 移动与放置 | 2 | 把容器放到盘子上 | `042` | 通过 | [MP4](https://my.feishu.cn/file/GRw8bG8DXoZjdNxr0gscjMbNnGh) | 成功¹ |
| 移动与放置 | 2 | 把空杯放到杯垫上 | `043` | 通过 | [MP4](https://my.feishu.cn/file/F2k1bHtnsoAfJgxh8lLcfsBjnQt) | 成功¹ |
| 移动与放置 | 2 | 把风扇朝向机器人放到色垫上 | `044` | 通过 | [MP4](https://my.feishu.cn/file/VciLbrvLKoj0ZGxk4Y0cX8XGn5e) | 成功¹ |
| 移动与放置 | 2 | 把鼠标放到色垫上 | `045` | 通过 | [MP4](https://my.feishu.cn/file/DEsIbRdxpo73qLxRP3RcFLtTn2f) | 成功¹ |
| 移动与放置 | 2 | 把物品放到秤上 | `046` | 通过 | [MP4](https://my.feishu.cn/file/Lq9TbbDImoH4EcxMsDxcbcZRnqc) | 成功¹ |
| 移动与放置 | 2 | 把物品放到支架上 | `047` | 通过 | [MP4](https://my.feishu.cn/file/RTrBb0yUcoZiqrxjGVGcn9CqnIh) | 成功¹ |
| 移动与放置 | 2 | 把手机放到手机架上 | `048` | 通过 | [MP4](https://my.feishu.cn/file/G4KybM5hyosa5ExV8kxce2GcnKd) | 成功¹ |
| 移动与放置 | 2 | 把鞋放到垫子上 | `049` | 失败 | [MP4](https://my.feishu.cn/file/GiQlbDoByoHlQJxRABFcjGVEnvf) | 待复核 |
| 移动与放置 | 2 | 把瓶子放进桌子左侧垃圾桶 | `050` | 通过 | [MP4](https://my.feishu.cn/file/QJEPbgwkDoZShDxhC9XcnKIynYe) | 成功¹ |

<details>
<summary>任务名、实际种子和指令原文</summary>

| 编&#8288;号 | 任&#8288;务&#8288;名 | 种&#8288;子 | 指&#8288;令&#8288;原&#8288;文 |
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
<summary>逐题片长、总耗时、Token 和估价</summary>

- **片长**　[录像](../../scripts/robotwin/replay.py)用独立机位离线回放，模型看不到这个视角。每秒 25 帧，首尾各停留约半秒，平均片长 41.1 秒。
- **总耗时**　从进程启动到退出，含环境启动、模型推理、感知、规划和动作执行，不含事后渲染。平均 154.2 秒。两者之差不能当作模型推理用时。

推理请求按服务回执计数。Token 为输入与输出之和，缓存输入已含在输入内。[估价](README.md#费用怎么算)不代表实付。

| 编&#8288;号 | 片&#8288;长&#8288;（秒） | 总&#8288;耗&#8288;时&#8288;（秒） | Token | 推&#8288;理&#8288;请&#8288;求 | 图&#8288;像 | 估&#8288;价&nbsp;$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `001` | 19.60 | 107.8 | 134,622 | 13 | 8 | 0.179 |
| `002` | 21.68 | 142.3 | 172,279 | 16 | 9 | 0.208 |
| `003` | 24.60 | 110.6 | 131,860 | 13 | 7 | 0.165 |
| `004` | 19.92 | 114.0 | 132,522 | 12 | 6 | 0.185 |
| `005` | 43.44 | 137.4 | 187,689 | 17 | 11 | 0.225 |
| `006` | 45.00 | 154.5 | 226,203 | 20 | 13 | 0.247 |
| `007` | 56.36 | 198.5 | 333,519 | 26 | 17 | 0.317 |
| `008` | 59.16 | 167.7 | 298,062 | 25 | 14 | 0.238 |
| `009` | 67.16 | 189.5 | 380,326 | 31 | 20 | 0.334 |
| `010` | 71.76 | 212.5 | 415,088 | 32 | 19 | 0.379 |
| `011` | 34.16 | 170.9 | 353,179 | 29 | 14 | 0.320 |
| `012` | 53.16 | 179.3 | 344,013 | 28 | 15 | 0.316 |
| `013` | 67.92 | 212.8 | 477,741 | 35 | 21 | 0.402 |
| `014` | 45.00 | 196.3 | 520,021 | 30 | 19 | 0.434 |
| `015` | 40.60 | 176.0 | 334,105 | 27 | 14 | 0.312 |
| `016` | 69.28 | 172.2 | 252,237 | 21 | 13 | 0.265 |
| `017` | 65.48 | 164.5 | 301,006 | 25 | 17 | 0.295 |
| `018` | 41.04 | 162.1 | 357,925 | 29 | 17 | 0.267 |
| `019` | 58.80 | 189.2 | 438,770 | 32 | 24 | 0.323 |
| `020` | 41.00 | 180.5 | 383,823 | 29 | 14 | 0.349 |
| `021` | 65.44 | 203.6 | 438,902 | 33 | 21 | 0.372 |
| `022` | 30.16 | 138.8 | 245,477 | 22 | 13 | 0.252 |
| `023` | 13.88 | 86.5 | 86,656 | 9 | 6 | 0.081 |
| `024` | 75.60 | 194.0 | 411,388 | 32 | 23 | 0.361 |
| `025` | 15.36 | 93.2 | 108,909 | 11 | 5 | 0.152 |
| `026` | 21.00 | 113.6 | 134,247 | 13 | 7 | 0.127 |
| `027` | 50.72 | 189.1 | 440,792 | 33 | 24 | 0.370 |
| `028` | 36.72 | 138.0 | 188,630 | 18 | 9 | 0.211 |
| `029` | 43.08 | 153.9 | 276,347 | 24 | 14 | 0.277 |
| `030` | 57.08 | 204.6 | 437,841 | 30 | 14 | 0.398 |
| `031` | 36.28 | 149.2 | 262,921 | 23 | 13 | 0.209 |
| `032` | 51.28 | 137.1 | 173,423 | 17 | 9 | 0.209 |
| `033` | 37.56 | 118.2 | 129,383 | 13 | 8 | 0.139 |
| `034` | 23.92 | 139.4 | 219,531 | 20 | 12 | 0.174 |
| `035` | 26.56 | 113.8 | 145,288 | 14 | 7 | 0.180 |
| `036` | 20.60 | 133.3 | 238,048 | 22 | 9 | 0.236 |
| `037` | 23.32 | 131.5 | 190,666 | 18 | 9 | 0.210 |
| `038` | 21.28 | 107.0 | 119,414 | 12 | 7 | 0.157 |
| `039` | 22.08 | 101.0 | 102,782 | 10 | 7 | 0.157 |
| `040` | 40.20 | 166.0 | 338,402 | 28 | 15 | 0.306 |
| `041` | 63.40 | 222.6 | 562,802 | 41 | 22 | 0.438 |
| `042` | 26.20 | 111.7 | 137,436 | 13 | 7 | 0.172 |
| `043` | 29.56 | 125.4 | 166,966 | 16 | 9 | 0.201 |
| `044` | 34.64 | 156.7 | 306,106 | 26 | 12 | 0.291 |
| `045` | 25.52 | 120.5 | 194,375 | 18 | 12 | 0.182 |
| `046` | 24.40 | 142.7 | 282,171 | 24 | 10 | 0.275 |
| `047` | 26.40 | 128.6 | 195,326 | 18 | 11 | 0.205 |
| `048` | 44.20 | 195.0 | 423,767 | 32 | 17 | 0.386 |
| `049` | 31.24 | 149.2 | 250,124 | 21 | 10 | 0.256 |
| `050` | 90.12 | 208.7 | 418,865 | 32 | 21 | 0.359 |

</details>

## 失败分析

14 题中，5 题未完成指令，8 题可能是指令与判据有差异，1 题的左右关系有待确认。以下分类只供复核，不改分。

| 编&#8288;号 | 初&#8288;步&#8288;分&#8288;类 | 观&#8288;察&#8288;结&#8288;果 | 人&#8288;工&#8288;复&#8288;核 |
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

展开下方编号可查指令原文、判定依据和录像时间点。判据持续时间按每秒 250 个物理步换算。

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

只比较 RoboTwin 2.0 的 **Clean** 成绩。Roz 使用环境判定，包含全部 50 题。各项目的训练数据、输入、初态数和时间预算不同，结果仅供参考。

### VLA · 视觉语言动作模型

这类模型根据图像和指令预测动作。按[官方逐题数据](https://robotwin-platform.github.io/data/robotwin_leaderboard.json)中的任务名对齐后，分别对六组任务取平均。总体按 50 题等权计算。

| 任&#8288;务&#8288;类&#8288;型 | Roz | RDT | π₀.₅ | X-&#8288;VLA | Xiaomi&nbsp;Robotics-&#8288;0 | EventVLA | SLA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 抓取抬升 | 4/4（100.0%） | 47.5% | 83.8% | 71.8% | 67.3% | 55.0% | 94.3% |
| 协作与交接 | 6/11（54.5%） | 28.4% | 56.2% | 67.7% | 48.8% | 53.4% | 80.4% |
| 排列与堆叠 | 5/6（83.3%） | 25.5% | 76.7% | 38.5% | 67.5% | 83.0% | 80.5% |
| 按压与开合 | 4/6（66.7%） | 52.2% | 67.7% | 69.5% | 74.8% | 72.0% | 89.7% |
| 姿态与工具 | 5/7（71.4%） | 61.6% | 89.4% | 85.7% | 78.0% | 77.4% | 92.1% |
| 移动与放置 | 12/16（75.0%） | 20.4% | 68.0% | 69.9% | 58.6% | 62.5% | 85.7% |
| **总体** | **36/50（72.0%）** | **34.50%** | **70.66%** | **67.96%** | **62.86%** | **65.58%** | **85.96%** |

榜单中 RDT 逐题微调，其余五种模型多任务联合训练。六种模型评测时均不要求实测深度，Roz 使用头部 RGB-D。

- [RDT](https://github.com/thu-ml/RoboticsDiffusionTransformer) 根据多视角图像和指令，一次预测一段双臂动作。
- [π₀.₅](https://arxiv.org/abs/2504.16054) 联合学习高层子任务和低层动作。
- [X-VLA](https://github.com/2toinf/X-VLA) 用可学习的提示向量适配不同机器人。
- [Xiaomi Robotics-0](https://arxiv.org/abs/2602.12684) 在执行时对齐相邻两段动作的时间步，减少停顿。
- [EventVLA](https://arxiv.org/abs/2606.20092) 检测关键事件，保留后续动作需要的视觉信息。
- [SLA](https://arxiv.org/abs/2611.08373) 在预训练和任务微调中学习三维空间关系。

### RUA · 机器人智能体

智能体通过工具或程序控制机器人。RoboScript 和 X-Harness 在正式执行前还会针对每道任务做准备。

| 方&#8288;法 | 基&#8288;模 | 最&#8288;早&#8288;发&#8288;布&#8288;时&#8288;间 | 成&#8288;功&#8288;率 | 平&#8288;均&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;耗&#8288;时 | 评&#8288;测&#8288;范&#8288;围 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| [Roz](#逐题结果) | GPT-6.3&nbsp;Astra<br>`medium` | 2026-12-31<br>（计划） | 72.0% | 274,842 | 154.2&nbsp;秒 | 50 题 × 1 个种子 |
| [VoxPoser](https://arxiv.org/html/2612.38306v2#A4.T8) | Claude&nbsp;Opus&nbsp;5.5 | [2023-07-12](https://arxiv.org/abs/2307.05973v1) | 19.6% | 未报告 | 未单列 | 50 题 × 5 个种子 |
| [OpenRUA](https://arxiv.org/html/2612.38306v2#A4.T8) | Claude&nbsp;Opus&nbsp;5.5 | [2026-09-14](https://github.com/terminalworld/OpenRUA/releases/tag/v0.0.7) | 82.4% | 未报告 | 未单列 | 50 题 × 5 个种子 |
| [ORA](https://arxiv.org/html/2612.38306v2#S4.T2) | Claude&nbsp;Opus&nbsp;5.5 | [2026-10-15](https://github.com/fast-rua/ORA#readme) | 88.8% | 未报告 | 未单列 | 50 题 × 5 个种子 |
| [WorldRUA](https://arxiv.org/html/2612.38306v2#S4.T2) | Claude&nbsp;Opus&nbsp;5.5 | [2026-12-23](https://arxiv.org/abs/2612.38306v1) | 96.4% | 未报告 | 未单列 | 50 题 × 5 个种子 |
| [RoboScript](https://arxiv.org/pdf/2611.12885#page=9) | GPT-6.1&nbsp;Sol | [2026-11-09](https://arxiv.org/abs/2611.12885v1) | 83.6% | 未单列 | 未单列 | 50 题 × 10 回合，先看示范 |
| [X-&#8288;Harness](https://arxiv.org/html/2611.34778v1#A7.T35) | Claude&nbsp;Opus&nbsp;5.5<br>+&nbsp;π₀.₅ | [2026-11-25](https://arxiv.org/abs/2611.34778v1) | 83.3% | — | 未单列 | 50 题，离线优化代码 |

VoxPoser、OpenRUA、ORA 和 WorldRUA 的成绩取自 WorldRUA 论文[表 2](https://arxiv.org/html/2612.38306v2#S4.T2)和[表 8](https://arxiv.org/html/2612.38306v2#A4.T8)。作者统一使用 Opus 5.5，每回合上限 30 分钟。

日期取项目最早可核实的发布记录，Roz 填写计划首发日期。“未单列”表示没有可直接比较的 Clean 单回合均值。

- **Roz** 可直接调工具，也可写短程序。平均输入含缓存，加上输出后每回合为 276,040&nbsp;Token，含失败回合。
- [VoxPoser](https://arxiv.org/abs/2307.05973) 把指令转换为三维空间中的目标和避让区域，用来规划运动。
- [OpenRUA](https://github.com/terminalworld/OpenRUA) 编写控制程序，通过 ROS 2 读取传感器和执行动作。
- [ORA](https://github.com/fast-rua/ORA) 根据观察结果调用工具或写 Python 程序，执行后再检查和纠正。
- [WorldRUA](https://github.com/WURO-AI/WorldRUA) 用 RGB-D 重建场景，在内部模型中预演动作。
- [RoboScript](https://archeone-ai.github.io/RoboScript/) 每题先看一条示范并练习，再固定任务记忆进行评测。
- [X-Harness](https://github.com/google-research/x-as-policies) 用 Opus 5.5 离线优化策略程序，执行时可调用冻结的 π₀.₅。这里取[表 35(a)](https://arxiv.org/html/2611.34778v1#A7.T35)的离线策略。“—”表示执行时不调用编程模型，离线优化仍会消耗 Token。

## 复现

按[版本说明](README.md#复现实验)检出 `c198b64`，保留默认模型、推理强度和信息权限。按[安装与运行说明](../../scripts/robotwin/README.md)准备资产、激活虚拟环境并启动 SAM 3（阈值 `0.35`）。

在同一终端的 RoboTwin 根目录执行。下例使用安装时设置的 `ROZ_ROOT` 和 `WORK`。

```bash
# 加载 Roz 和 RoboTwin，启用工具调用和短程序混用的模式。
export PYTHONPATH="$ROZ_ROOT/src:$PWD" ROZ_POLICY_MODE=hybrid

# 新建本次输出目录，避免覆盖已有结果。
RUN=$(mktemp -d "$WORK/robotwin.XXXXXXXX")

# 在线执行第 001 题，从种子 2 开始，会消耗模型额度。
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$RUN/episode" --seed 2

# 查看实际种子、跳过的初态和环境判定。
cat "$RUN/episode/result.json"

# 离线重放已保存的动作，核对终局并生成 review/replay.mp4。
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$RUN/episode" --video-dir "$RUN/review"
```

复现全部 50 题时，按[任务清单](../../configs/robotwin/tasks.json)依次替换 `grab_roller`，每题新建输出目录。`030` 也从种子 `2` 开始，由环境顺延。已有有效终局的失败回合照常计分。
