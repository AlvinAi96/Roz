# LIBERO-PRO

[实验总览](README.md) · [逐题录像](#逐题结果) · [失败分析](#失败分析) · [同类项目](#同类项目) · [复现](#复现)

**通过 36/40（90.0%）**。平均每回合 272.5 秒、674,758 Token，估价 0.505 美元。

空间、物体、目标三组均为 10/10。长程为 6/10。

模型为 `gpt-6.3-astra`，推理强度为 `medium`，混合使用工具调用和短程序。

## 基准介绍

机器人要辨认目标物及相对位置，再按指令抓取、放置或操作家具。

**基准官方介绍：**[项目与评测配置](https://github.com/Zxy-MLlab/LIBERO-PRO) · [原始 LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)

| 项目 | 说明 |
|---|---|
| 硬件平台 | Franka Panda 单臂，平行夹爪，关节位置控制 |
| 仿真环境 | [LIBERO-PRO 运行版本](https://github.com/uynitsuj/LIBERO-PRO/tree/47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a)，robosuite 1.4.0，MuJoCo 3.3.0 |
| 可用观测 | 场景相机、腕部相机、深度、标定和关节读数 |
| 任务规模 | 本次选用空间、物体、目标、长程四组，每组 10 题 |

## 评测方法

**官方评测**　[官方方案](https://github.com/Zxy-MLlab/LIBERO-PRO)对物体外观、位置、指令语义、任务和环境施加可组合的扰动，观察同一策略在不同条件下的表现。总回合数取决于选定的扰动和初态。

**Roz 评测**　40 题各跑 1 次。四组交替，每题取一个预先固定的初态。

- **初态**　`seed` 是对应任务 `.pruned_init` 中的状态索引，范围 0–49。初态已经满足目标时不计分。
- **上限**　外层请求和内部操作各 128 次，10,000 个控制步（含 50 步预留），回合预算 5,400 秒。
- **判分**　按[任务原生判据](../../src/roz/benchmarks/libero/backend.py)核对终局。录像来自动作重放。
- **运行**　2026 年 12 月 29 日 12:15–14:08（上海时间），一张 RTX 4090，最多同时运行两题。40 题均为首次完整执行，无补测。

本次使用四组基础任务，未遍历五类扰动。结果仅供参考，不能代表完整泛化成绩。

[基准实现](../../src/roz/benchmarks/libero/README.md) · [任务清单](../../configs/libero/tasks.json) · [预算与初态](../../configs/libero/run.json) · [允许的工具](../../configs/libero/tools.json)

## 结果汇总

| 任&#8288;务&#8288;类&#8288;型 | 本&#8288;组&#8288;首&#8288;题&#8288;指&#8288;令 | 首&#8288;题&#8288;视&#8288;频 | 通&#8288;过 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- |
| 空间 | 把饼干盒旁的黑碗放到盘上 | `001` | 10/10（100.0%） | 待复核 10 例 |
| 物体 | 把巧克力布丁放进篮子 | `002` | 10/10（100.0%） | 待复核 10 例 |
| 目标 | 拉开最上层抽屉并放入碗 | `003` | 10/10（100.0%） | 待复核 10 例 |
| 长程 | 把白杯放到盘上，布丁放在盘右侧 | `004` | 6/10（60.0%） | 待复核 10 例 |

## 逐题结果

登录有权限的飞书账号，点击「视频观看」列的 **MP4**。离线时可在私有复现包的 `review/index.html` 按编号查找。

指令原文和用量见表后。人工复核单独记录，保留环境原判。

| 类&#8288;型 | 初&#8288;态 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | --- |
| 空间 | 36 | 把饼干盒旁的黑碗放到盘上 | `001` | 通过 | [MP4](https://my.feishu.cn/file/Ji2Ub6iFUoeQFVx4tqkc2uYTndc) | 待复核 |
| 物体 | 40 | 把巧克力布丁放进篮子 | `002` | 通过 | [MP4](https://my.feishu.cn/file/Y5kdbqjQBoEX8OxFJ3Yc1uP2nbd) | 待复核 |
| 目标 | 11 | 拉开最上层抽屉并放入碗 | `003` | 通过 | [MP4](https://my.feishu.cn/file/N1WXb9Eq9oEePwxWdvLc6aVSnmd) | 待复核 |
| 长程 | 35 | 把白杯放到盘上，布丁放在盘右侧 | `004` | 通过 | [MP4](https://my.feishu.cn/file/QgcVb6EBOos22Cx8FIUc2wEdnTh) | 待复核 |
| 空间 | 3 | 把炉子上的黑碗放到盘上 | `005` | 通过 | [MP4](https://my.feishu.cn/file/SF7HbJkwholAOLx1djucQcH5noA) | 待复核 |
| 物体 | 27 | 把番茄酱放进篮子 | `006` | 通过 | [MP4](https://my.feishu.cn/file/MoU9bHanGoZtM7xATk8c3tYRn3b) | 待复核 |
| 目标 | 30 | 把盘子推到炉子前 | `007` | 通过 | [MP4](https://my.feishu.cn/file/YeUgbmggHoFmGGxmP3dc7mqqnle) | 待复核 |
| 长程 | 40 | 把两个摩卡壶放到炉子上 | `008` | 通过 | [MP4](https://my.feishu.cn/file/YwV2boe95oKzz2xUamxcBMd1n9d) | 待复核 |
| 空间 | 14 | 把饼干盒上的黑碗放到盘上 | `009` | 通过 | [MP4](https://my.feishu.cn/file/YPzpb3zXToxyJhxdN3zcir6dnnf) | 待复核 |
| 物体 | 0 | 把牛奶放进篮子 | `010` | 通过 | [MP4](https://my.feishu.cn/file/ZWdZbSfPUoaLuTxniOtcoOLBnhd) | 待复核 |
| 目标 | 16 | 把奶油奶酪放到碗上 | `011` | 通过 | [MP4](https://my.feishu.cn/file/RDJhbqbaco2Noux6C77c7VBLnHd) | 待复核 |
| 长程 | 26 | 打开炉子并放上摩卡壶 | `012` | 通过 | [MP4](https://my.feishu.cn/file/Xd0obFpxkoeVpPxELXKcJ7Awnsf) | 待复核 |
| 空间 | 49 | 把木柜上层抽屉里的黑碗放到盘上 | `013` | 通过 | [MP4](https://my.feishu.cn/file/RTA3buBO0otqEqxW7mIcRveHnHg) | 待复核 |
| 物体 | 19 | 把烧烤酱放进篮子 | `014` | 通过 | [MP4](https://my.feishu.cn/file/BWZcbT1vzo37rGxCvk4cx467nbb) | 待复核 |
| 目标 | 28 | 打开炉子 | `015` | 通过 | [MP4](https://my.feishu.cn/file/MuWVbqjIFo6neYxGhZOcGstZn1K) | 待复核 |
| 长程 | 27 | 把奶油奶酪盒和黄油放进篮子 | `016` | 通过 | [MP4](https://my.feishu.cn/file/HVdtbRMpXoW4luxicPUc0yyQnBd) | 待复核 |
| 空间 | 7 | 把烤盅上的黑碗放到盘上 | `017` | 通过 | [MP4](https://my.feishu.cn/file/PCqFbUHYCoQCKxxisgmchAQ9nCe) | 待复核 |
| 物体 | 2 | 把橙汁放进篮子 | `018` | 通过 | [MP4](https://my.feishu.cn/file/Cqmbbfn11oeXKkxleJgcDFLmnkc) | 待复核 |
| 目标 | 20 | 把酒瓶放到柜顶 | `019` | 通过 | [MP4](https://my.feishu.cn/file/LkzMbZUidoMpE0xZasfcY9JNnGh) | 待复核 |
| 长程 | 36 | 把字母汤和奶油奶酪盒放进篮子 | `020` | 失败 | [MP4](https://my.feishu.cn/file/Owp6bdZAloCHZPxcz1vcik96nCc) | 待复核 |
| 空间 | 7 | 把盘子与烤盅之间的黑碗放到盘上 | `021` | 通过 | [MP4](https://my.feishu.cn/file/XYUqbvP2co8oJkxKrf5cs9ZCndh) | 待复核 |
| 物体 | 17 | 把沙拉酱放进篮子 | `022` | 通过 | [MP4](https://my.feishu.cn/file/XsJMbKCuioewOCxknh4cHjAwnRf) | 待复核 |
| 目标 | 9 | 拉开柜子中层抽屉 | `023` | 通过 | [MP4](https://my.feishu.cn/file/JIiWbwf6ro9rVcxqEdKclhZynYb) | 待复核 |
| 长程 | 25 | 把黄白杯放入微波炉并关门 | `024` | 失败 | [MP4](https://my.feishu.cn/file/IQiIb0q8aoGlDqxgKH7c8D1Snrf) | 待复核 |
| 空间 | 22 | 把烤盅旁的黑碗放到盘上 | `025` | 通过 | [MP4](https://my.feishu.cn/file/M2vKbuWUVoi02OxN8kRccD3InCc) | 待复核 |
| 物体 | 33 | 把奶油奶酪放进篮子 | `026` | 通过 | [MP4](https://my.feishu.cn/file/FBwgb1L9VowHCAx8Z7bcas30nnR) | 待复核 |
| 目标 | 16 | 把碗放到炉子上 | `027` | 通过 | [MP4](https://my.feishu.cn/file/XQcbb2Qb7oUIeDxfJ7rcmKD0n4g) | 待复核 |
| 长程 | 4 | 把字母汤和番茄酱放进篮子 | `028` | 通过 | [MP4](https://my.feishu.cn/file/EZ9Cb9gjMoF28Pxecf5c1WlNnLd) | 待复核 |
| 空间 | 30 | 把木柜上的黑碗放到盘上 | `029` | 通过 | [MP4](https://my.feishu.cn/file/VHABbVlUoo2fh4xOk5BcIKz7nUg) | 待复核 |
| 物体 | 11 | 把番茄沙司放进篮子 | `030` | 通过 | [MP4](https://my.feishu.cn/file/P2TIb5BbOob3jOx7927c32TVnce) | 待复核 |
| 目标 | 32 | 把碗放到柜顶 | `031` | 通过 | [MP4](https://my.feishu.cn/file/HmmZb7Xrgo0AOKx4bG3ca5Xhn2b) | 待复核 |
| 长程 | 18 | 把书放到收纳盒后格 | `032` | 失败 | [MP4](https://my.feishu.cn/file/Aj7zbHhTGojAGdxJ4nzcLUXLnPg) | 待复核 |
| 空间 | 13 | 把盘子旁的黑碗放到盘上 | `033` | 通过 | [MP4](https://my.feishu.cn/file/PxLibLQxpoNBNox5w8DciBA9nVe) | 待复核 |
| 物体 | 33 | 把黄油放进篮子 | `034` | 通过 | [MP4](https://my.feishu.cn/file/XP7KbtT0poTMLkxDHmGcIywTnMe) | 待复核 |
| 目标 | 11 | 把酒瓶放到架上 | `035` | 通过 | [MP4](https://my.feishu.cn/file/AjF7b0SLJoDmJXx9krFc9IXbnyh) | 待复核 |
| 长程 | 28 | 把黑碗放入底层抽屉并关上 | `036` | 通过 | [MP4](https://my.feishu.cn/file/ZpPeb9ojro5K8BxOPfuc34wlnIc) | 待复核 |
| 空间 | 37 | 把桌面中央的黑碗放到盘上 | `037` | 通过 | [MP4](https://my.feishu.cn/file/ValMbaVXuosXFgxRKTUcQGdqnO5) | 待复核 |
| 物体 | 49 | 把字母汤放进篮子 | `038` | 通过 | [MP4](https://my.feishu.cn/file/Br60bsCYpo8JEqxSABRccKa8nDe) | 待复核 |
| 目标 | 15 | 把碗放到盘上 | `039` | 通过 | [MP4](https://my.feishu.cn/file/Zky8bqhvgobPkbxnggKcSFX5nFc) | 待复核 |
| 长程 | 47 | 白杯放在左盘，黄白杯放在右盘 | `040` | 失败 | [MP4](https://my.feishu.cn/file/IPRKbYBMqo9RubxoOwccL77qn8g) | 待复核 |

<details>
<summary>任务名与指令原文</summary>

| 视&#8288;频 | 任&#8288;务&#8288;名 | 初&#8288;态 | 指&#8288;令 |
| --- | --- | --- | --- |
| `001` | `spatial-06-36` | 36 | pick the akita black bowl next to the cookies box and place it on the plate |
| `002` | `object-08-40` | 40 | pick the chocolate pudding and place it in the basket |
| `003` | `goal-03-11` | 11 | open the top layer of the drawer and put the bowl inside |
| `004` | `long-06-35` | 35 | put the white mug on the plate and put the chocolate pudding to the right of the plate |
| `005` | `spatial-07-03` | 3 | pick the akita black bowl on the stove and place it on the plate |
| `006` | `object-05-27` | 27 | pick the tomato sauce and place it in the basket |
| `007` | `goal-05-30` | 30 | push the plate to the front of the stove |
| `008` | `long-08-40` | 40 | put both moka pots on the stove |
| `009` | `spatial-03-14` | 14 | pick the akita black bowl on the cookies box and place it on the plate |
| `010` | `object-07-00` | 0 | pick the milk and place it in the basket |
| `011` | `goal-06-16` | 16 | put the cream cheese on the bowl |
| `012` | `long-02-26` | 26 | turn on the stove and put the moka pot on it |
| `013` | `spatial-04-49` | 49 | pick the akita black bowl in the top layer of the wooden cabinet and place it on the plate |
| `014` | `object-03-19` | 19 | pick the bbq sauce and place it in the basket |
| `015` | `goal-07-28` | 28 | turn on the stove |
| `016` | `long-01-27` | 27 | put both the cream cheese box and the butter in the basket |
| `017` | `spatial-05-07` | 7 | pick the akita black bowl on the ramekin and place it on the plate |
| `018` | `object-09-02` | 2 | pick the orange juice and place it in the basket |
| `019` | `goal-02-20` | 20 | put the wine bottle on the top of the drawer |
| `020` | `long-07-36` | 36 | put both the alphabet soup and the cream cheese box in the basket |
| `021` | `spatial-00-07` | 7 | pick the akita black bowl between the plate and the ramekin and place it on the plate |
| `022` | `object-02-17` | 17 | pick the salad dressing and place it in the basket |
| `023` | `goal-00-09` | 9 | open the middle layer of the drawer |
| `024` | `long-09-25` | 25 | put the yellow and white mug in the microwave and close it |
| `025` | `spatial-01-22` | 22 | pick the akita black bowl next to the ramekin and place it on the plate |
| `026` | `object-01-33` | 33 | pick the cream cheese and place it in the basket |
| `027` | `goal-01-16` | 16 | put the bowl on the stove |
| `028` | `long-00-04` | 4 | put both the alphabet soup and the tomato sauce in the basket |
| `029` | `spatial-09-30` | 30 | pick the akita black bowl on the wooden cabinet and place it on the plate |
| `030` | `object-04-11` | 11 | pick the ketchup and place it in the basket |
| `031` | `goal-04-32` | 32 | put the bowl on the top of the drawer |
| `032` | `long-05-18` | 18 | pick up the book and place it in the back compartment of the caddy |
| `033` | `spatial-08-13` | 13 | pick the akita black bowl next to the plate and place it on the plate |
| `034` | `object-06-33` | 33 | pick the butter and place it in the basket |
| `035` | `goal-09-11` | 11 | put the wine bottle on the rack |
| `036` | `long-03-28` | 28 | put the black bowl in the bottom drawer of the cabinet and close it |
| `037` | `spatial-02-37` | 37 | pick the akita black bowl from table center and place it on the plate |
| `038` | `object-00-49` | 49 | pick the alphabet soup and place it in the basket |
| `039` | `goal-08-15` | 15 | put the bowl on the plate |
| `040` | `long-04-47` | 47 | put the white mug on the left plate and put the yellow and white mug on the right plate |

</details>

<details>
<summary>逐题耗时、Token 和估价</summary>

耗时从启动到退出，含模型等待和控制执行，不含事后录像。推理请求按服务回执计数。Token 为输入与输出之和，缓存输入已含在输入内。估价不代表实付。

| 视&#8288;频 | 秒 | Token | 推&#8288;理&#8288;请&#8288;求 | 图&#8288;像 | 估&#8288;价&nbsp;$ |
| --- | --- | --- | --- | --- | --- |
| `001` | 191.8 | 377,428 | 17 | 5 | 0.398 |
| `002` | 200.8 | 354,211 | 26 | 8 | 0.316 |
| `003` | 430.7 | 1,278,273 | 71 | 33 | 0.817 |
| `004` | 275.9 | 893,677 | 36 | 14 | 0.656 |
| `005` | 207.7 | 240,309 | 18 | 7 | 0.260 |
| `006` | 170.8 | 183,274 | 15 | 5 | 0.152 |
| `007` | 403.8 | 1,178,049 | 64 | 27 | 0.757 |
| `008` | 371.9 | 1,189,623 | 66 | 25 | 0.774 |
| `009` | 175.0 | 199,878 | 13 | 4 | 0.297 |
| `010` | 168.5 | 160,884 | 13 | 4 | 0.198 |
| `011` | 179.0 | 257,697 | 19 | 7 | 0.265 |
| `012` | 351.4 | 1,006,714 | 62 | 26 | 0.663 |
| `013` | 201.0 | 306,160 | 15 | 6 | 0.340 |
| `014` | 242.8 | 466,571 | 32 | 13 | 0.383 |
| `015` | 200.9 | 350,619 | 24 | 10 | 0.317 |
| `016` | 326.0 | 738,661 | 46 | 19 | 0.540 |
| `017` | 191.8 | 395,446 | 19 | 7 | 0.377 |
| `018` | 163.9 | 213,305 | 12 | 4 | 0.287 |
| `019` | 227.7 | 390,657 | 28 | 11 | 0.348 |
| `020` | 690.7 | 2,657,816 | 119 | 57 | 1.504 |
| `021` | 195.7 | 305,829 | 17 | 6 | 0.322 |
| `022` | 173.3 | 177,865 | 15 | 5 | 0.151 |
| `023` | 401.3 | 1,106,942 | 62 | 27 | 0.741 |
| `024` | 661.3 | 2,871,239 | 90 | 40 | 1.654 |
| `025` | 223.4 | 356,830 | 25 | 10 | 0.329 |
| `026` | 310.6 | 443,676 | 23 | 15 | 0.515 |
| `027` | 328.0 | 1,016,397 | 42 | 18 | 0.706 |
| `028` | 397.4 | 1,024,319 | 58 | 25 | 0.690 |
| `029` | 183.2 | 192,298 | 16 | 6 | 0.211 |
| `030` | 172.6 | 146,222 | 12 | 5 | 0.188 |
| `031` | 192.2 | 364,180 | 19 | 7 | 0.354 |
| `032` | 299.6 | 1,137,284 | 48 | 19 | 0.783 |
| `033` | 194.1 | 355,399 | 17 | 5 | 0.366 |
| `034` | 197.5 | 266,610 | 20 | 8 | 0.265 |
| `035` | 315.8 | 1,358,040 | 47 | 17 | 0.958 |
| `036` | 346.0 | 956,495 | 54 | 21 | 0.659 |
| `037` | 202.1 | 244,195 | 18 | 7 | 0.253 |
| `038` | 300.2 | 979,001 | 40 | 17 | 0.689 |
| `039` | 180.4 | 205,836 | 17 | 7 | 0.218 |
| `040` | 253.0 | 642,407 | 28 | 10 | 0.517 |

</details>

## 失败分析

先看双视角录像，再用封存后的逐步回放核对各个子目标。下列分类供人工复核。未把判据、终局或历史动作传回模型。

| 视&#8288;频 | 分&#8288;类 | 核&#8288;对&#8288;重&#8288;点 | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- |
| `020` | 执行失败 | 汤罐已入篮，奶酪盒留在桌上 | 待复核 |
| `024` | 执行失败 | 黄白杯在炉门前侧翻，门没关上 | 待复核 |
| `032` | 疑似判据差异 | 书留在后格，判定点沿高度方向越界 3.48 毫米 | 待复核 |
| `040` | 疑似判据差异 | 两只杯子都接触对应盘子，右杯中心偏移超出判据 | 待复核 |

<details>
<summary>020 · 把字母汤和奶油奶酪盒放进篮子</summary>

> put both the alphabet soup and the cream cheese box in the basket

汤罐放进篮子后，抓奶酪盒时夹爪在下降途中带翻了篮子。第 47 项操作未能完成下降，此后有 13 次路径执行用尽跟踪步数，共占 1,490 个控制步。终帧里篮子已扶正，奶酪盒仍在篮外。封存后逐步重放，只有汤罐满足入篮条件。

视频 00:23–00:42、02:33–02:48 · 3,360 个控制步

</details>

<details>
<summary>024 · 把黄白杯放入微波炉并关门</summary>

> put the yellow and white mug in the microwave and close it

夹爪抓住了杯柄。第 44 项操作向微波炉内送杯，300 步后仍未到达预定位置。杯子随后侧翻，后续尝试没能把它送进去。封存后重放确认杯子仍在炉外，门也没关上。

视频 00:10–00:52、01:12–01:23 · 1,663 个控制步

</details>

<details>
<summary>032 · 把书放到收纳盒后格</summary>

> pick up the book and place it in the back compartment of the caddy

夹爪松开、退让后，画面里书仍直立在收纳盒中间的后格。封存后逐步重放，书与收纳盒有接触，原生判据使用的参考点沿高度方向超出区域 3.48 毫米。请结合腕部画面复核书是否由隔板托住。保留原生失败。

视频 00:36–00:44 · 884 个控制步

</details>

<details>
<summary>040 · 白杯放在左盘，黄白杯放在右盘</summary>

> put the white mug on the left plate and put the yellow and white mug on the right plate

左边白杯和右边黄白杯看起来都已放到各自的盘子上。两次搬运均触及 280 步的跟踪上限，随后模型单独松爪。封存后重放确认两杯都与对应盘子接触。左杯中心偏移 19.2 毫米，右杯偏移 33.8 毫米，后者未满足小于 30 毫米的原生条件。保留原判，待人工复核。

视频 00:20–00:24、00:48–00:52 · 1,044 个控制步

</details>

<details>
<summary>为什么不直接拦截判为有风险的路径</summary>

封存后另外恢复 6 个检查点，只调用 `check_collision`。使用原设备、机器人几何和当时可见的深度，没有新增控制步。查询不改变正式结果。

| 视&#8288;频 | 操&#8288;作 | 预&#8288;检 | 实&#8288;跑 |
| --- | --- | --- | --- |
| `020` | 10、47 | 接近路径分别通过、未知 | 第一次抓取成功，第二次下降受阻 |
| `020` | 63、65 | 都有遮挡，均为未知 | 一次到达，一次超时 |
| `024` | 38、44 | 都提示可见表面可能挡住夹爪 | 一次到达，一次超时 |

同样的预检提示下，实际动作有时到达目标，有时超时。因此只提示风险，不据此终止任务。

</details>

## 同类项目

Roz 在 LIBERO-PRO 基础场景中每题只测一个初态。下列项目使用标准 LIBERO 或额外扰动，任务、初态和预算不同，成功率仅供参考。

### VLA · 视觉语言动作模型

这类模型根据图像和指令直接预测动作。右侧三列均为标准 LIBERO 的微调成绩。

| 任&#8288;务&#8288;类&#8288;型 | Roz&#8288;（PRO&nbsp;基&#8288;础） | OpenVLA | π₀.₅ | OpenVLA-&#8288;OFT |
| --- | ---: | ---: | ---: | ---: |
| 空间 | 10/10（100.0%） | 84.7% | 98.8% | 97.6% |
| 物体 | 10/10（100.0%） | 88.4% | 98.2% | 98.4% |
| 目标 | 10/10（100.0%） | 79.2% | 98.0% | 97.9% |
| 长程 | 6/10（60.0%） | 53.7% | 92.4% | 94.5% |
| **总体** | **36/40（90.0%）** | **76.5%** | **96.85%** | **97.1%** |

- [OpenVLA](https://arxiv.org/abs/2406.09246) 把机械臂的位移、旋转和夹爪动作编码为离散符号，逐个生成。
- [π₀.₅](https://arxiv.org/abs/2504.16054) 用多种机器人的数据联合学习子任务和动作。表中采用 [openpi 微调 3 万步的官方结果](https://github.com/Physical-Intelligence/openpi/blob/main/examples/libero/README.md#results)。
- [OpenVLA-OFT](https://github.com/moojink/openvla-oft) 基于 OpenVLA 并行预测接下来 8 步的连续动作。[论文表 I](https://arxiv.org/html/2502.19645v1#S5.T1)列出 OpenVLA 和 OFT 的成绩，OFT 每题测 50 次。

### RUA · 机器人智能体

这类智能体用工具或程序控制机器人。表中只列未额外训练智能体的设置。点击方法名可查看成绩来源。

| 方&#8288;法 | 成&#8288;功&#8288;率 | LIBERO-&#8288;PRO&nbsp;评&#8288;测&#8288;范&#8288;围 |
| --- | ---: | --- |
| [Roz](#逐题结果) | 90.0% | 四组基础任务，40 题各 1 个初态 |
| [CaP-Agent0](https://arxiv.org/html/2610.02459v1#S4.T1.st2) | 18.2% | 空间、物体、目标三组，交换位置或更改任务 |
| [OpenRUA](https://arxiv.org/html/2610.02459v1#S4.T1.st2) | 87.0% | 四组含长程，40 题 × 2 种扰动（位置、任务）× 10 个初态 |
| [RPent](https://arxiv.org/html/2610.01939v1#S4.T3) | 74.0% | 四组扰动任务，40 题 × 5 个种子 |
| [PyRUA-Lean](https://arxiv.org/html/2610.01939v1#S4.T3) | 82.0% | 与 RPent 使用同一批 40 题和 5 个种子 |
| [Free-RUA](https://arxiv.org/html/2612.32974v1#S4.T2) | 83.8%&nbsp;/&nbsp;80.0% | 仅物体组，10 题 × 4 种扰动 × 2 个初态 |

- [CaP-Agent0](https://github.com/capgym/cap-x) 对比动作前后的画面，用多轮反馈修正控制程序。
- [OpenRUA](https://github.com/terminalworld/OpenRUA) 让 Claude Opus 5 通过 ROS 2 读取传感器并编写控制程序，每回合从空白工作区开始。
- [RPent 和 PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean) 使用同一模型 GPT-6 Astra，均停用 VLA 和操作指南。前者逐次调用工具，后者用 Python 串联多步操作，按需取图。
- [Free-RUA](https://arxiv.org/abs/2612.32974) 用视觉语言模型选择目标，再用深度和几何关系计算夹爪位置。两项成绩依次对应 Qwen3.8-27B 和 InternVL3.5-14B。

## 复现

从[评测所用的代码版本](https://github.com/AlvinAi96/Roz/tree/7e4402d70b84d738eb539f215380a8523ad34395)运行，保持 `gpt-6.3-astra`、`medium`、`hybrid` 和默认信息权限。

按[环境与运行](../../scripts/libero/README.md)配置分割和逆解服务，并确认 Codex CLI 已登录。已有开发记录时，`DEV` 指向原目录。

以下命令在仓库根目录运行清单首题。单卡机器请把下方两处 GPU 编号都改为 `0`。

```bash
# 加载当前仓库的代码，启用工具调用和短程序混合模式。
export PYTHONPATH="$PWD/src:$PWD" ROZ_POLICY_MODE=hybrid

# 列出 40 道任务的编号、任务名和初态。
python -m scripts.benchmarks libero

# 指定用于检查初态是否重复的开发记录目录。
DEV="${DEV:-$HOME/roz-runs/development}"

# 为本回合指定新的输出路径，避免覆盖已有记录。
OUT="$HOME/roz-runs/libero-$(date +%s)"

# 如果开发记录目录还不存在，先创建它。
mkdir -p "$DEV"

# 在 GPU 1 上运行首题，把饼干盒旁的黑碗放到盘上。这一步会调用在线模型。
python scripts/libero/run.py --case spatial-06-36 --gpu 1 \
  --output "$OUT" --development-root "$DEV" --run

# 让 MuJoCo 在同一张 GPU 上离屏渲染录像。
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl MUJOCO_EGL_DEVICE_ID=1

# 回放本回合的动作，核对执行结果并把录像写入 video 目录。
python scripts/libero/render.py --plan "$OUT/batch/plan.json" --out "$OUT/video"
```
