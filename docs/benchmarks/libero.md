# LIBERO-PRO

[实验总览](README.md) · [逐题录像](#逐题结果) · [失败分析](#失败分析) · [同类项目](#同类项目) · [复现](#复现)

**环境判定 36/40（90.0%）**　·　**复核后 38/40（95.0%）**

平均每回合 272.5 秒、674,758 Token，估价 0.505 美元。

空间、物体、目标三组均为 10/10。长程环境判定为 6/10，复核后为 8/10。

模型为 `gpt-6.3-astra`，推理强度为 `medium`，混合使用工具调用和短程序。

## 基准介绍

机器人要辨认目标物及相对位置，再按指令抓取、放置或操作家具。

**基准官方介绍：**[项目与评测配置](https://github.com/Zxy-MLlab/LIBERO-PRO) · [原始 LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)

| 项&#8288;目 | 说&#8288;明 |
|---|---|
| 硬件平台 | Franka Panda 单臂，平行夹爪，关节位置控制 |
| 仿真环境 | [LIBERO-PRO 运行版本](https://github.com/uynitsuj/LIBERO-PRO/tree/47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a)，robosuite 1.4.0，MuJoCo 3.3.0 |
| 可用观测 | 场景相机、腕部相机、深度、标定和关节读数 |
| 任务规模 | 本次选用空间、物体、目标、长程四组，每组 10 题 |

## 评测方法

**官方评测**　[官方方案](https://github.com/Zxy-MLlab/LIBERO-PRO)对物体外观、位置、指令语义、任务和环境施加可组合的扰动，观察同一策略在不同条件下的表现。总回合数取决于选定的扰动和初态。

**Roz 评测**　40 题各跑 1 次。四组交替，每题取一个预先固定的初态。

- **初态**　`seed` 是对应任务 `.pruned_init` 中的状态索引，范围 0–49。初态已经满足目标时不计分。
- **动作策略**　40 个回合均未注册外部动作服务，也未调用 [`execute_learned_policy` 或 `run_vla`](../../src/roz/tools/action/single/README.md#可选策略)。
- **上限**　外层请求和内部操作各 128 次，10,000 个控制步（含 50 步预留），回合预算 5,400 秒。
- **判分**　按[任务原生判据](../../src/roz/benchmarks/libero/backend.py)核对终局。录像来自动作重放。
- **运行**　2026 年 12 月 29 日 12:15–14:08（上海时间），一张 RTX 4090，最多同时运行两题。40 题均为首次完整执行，无补测。

本次使用四组基础任务，未遍历五类扰动。结果仅供参考，不能代表完整泛化成绩。

[基准实现](../../src/roz/benchmarks/libero/README.md) · [任务清单](../../configs/libero/tasks.json) · [预算与初态](../../configs/libero/run.json) · [允许的工具](../../configs/libero/tools.json)

## 结果汇总

| 任&#8288;务&#8288;类&#8288;型 | 本&#8288;组&#8288;首&#8288;题&#8288;指&#8288;令 | 首&#8288;题&#8288;视&#8288;频 | 环&#8288;境&#8288;判&#8288;定 | 复&#8288;核&#8288;后 |
| --- | --- | --- | --- | --- |
| 空间 | 把饼干盒旁的黑碗放到盘上 | `001` | 10/10（100.0%） | 10/10（100.0%） |
| 物体 | 把巧克力布丁放进篮子 | `002` | 10/10（100.0%） | 10/10（100.0%） |
| 目标 | 拉开最上层抽屉并放入碗 | `003` | 10/10（100.0%） | 10/10（100.0%） |
| 长程 | 把白杯放到盘上，布丁放在盘右侧 | `004` | 6/10（60.0%） | 8/10（80.0%） |

## 逐题结果

点击「视频观看」列的 **MP4** 即可观看，无需登录飞书。左侧是场景相机，右侧是腕部相机。

**1 倍速只回放仿真动作，不含模型推理等待。** 第 `001` 题录像长 24.7 秒，实际耗时 191.8 秒。

**成功¹** 表示沿用环境原判，共 36 题。另 [4 题](#失败分析)经录像复核，`032`、`040` 计为成功。

**总耗时** 从进程启动到退出，包含模型推理等待，不含事后渲染。**Token** 为输入（含缓存）与输出之和。

| 类&#8288;型 | 初&#8288;态 | 任&#8288;务&#8288;指&#8288;令 | 编&#8288;号 | 判&#8288;定 | 视&#8288;频&#8288;观&#8288;看 | 总&#8288;耗&#8288;时&#8288;（&#8288;秒&#8288;） | Token | 人&#8288;工&#8288;复&#8288;核 |
| --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| 空间 | 36 | 把饼干盒旁的黑碗放到盘上 | `001` | 通过 | [MP4](https://my.feishu.cn/file/Ji2Ub6iFUoeQFVx4tqkc2uYTndc) | 191.8 | 377,428 | 成功¹ |
| 物体 | 40 | 把巧克力布丁放进篮子 | `002` | 通过 | [MP4](https://my.feishu.cn/file/Y5kdbqjQBoEX8OxFJ3Yc1uP2nbd) | 200.8 | 354,211 | 成功¹ |
| 目标 | 11 | 拉开最上层抽屉并放入碗 | `003` | 通过 | [MP4](https://my.feishu.cn/file/N1WXb9Eq9oEePwxWdvLc6aVSnmd) | 430.7 | 1,278,273 | 成功¹ |
| 长程 | 35 | 把&#8288;白&#8288;杯&#8288;放&#8288;到&#8288;盘&#8288;上&#8288;，&#8288;布&#8288;丁&#8288;放&#8288;在&#8288;盘&#8288;右&#8288;侧 | `004` | 通过 | [MP4](https://my.feishu.cn/file/QgcVb6EBOos22Cx8FIUc2wEdnTh) | 275.9 | 893,677 | 成功¹ |
| 空间 | 3 | 把炉子上的黑碗放到盘上 | `005` | 通过 | [MP4](https://my.feishu.cn/file/SF7HbJkwholAOLx1djucQcH5noA) | 207.7 | 240,309 | 成功¹ |
| 物体 | 27 | 把番茄酱放进篮子 | `006` | 通过 | [MP4](https://my.feishu.cn/file/MoU9bHanGoZtM7xATk8c3tYRn3b) | 170.8 | 183,274 | 成功¹ |
| 目标 | 30 | 把盘子推到炉子前 | `007` | 通过 | [MP4](https://my.feishu.cn/file/YeUgbmggHoFmGGxmP3dc7mqqnle) | 403.8 | 1,178,049 | 成功¹ |
| 长程 | 40 | 把两个摩卡壶放到炉子上 | `008` | 通过 | [MP4](https://my.feishu.cn/file/YwV2boe95oKzz2xUamxcBMd1n9d) | 371.9 | 1,189,623 | 成功¹ |
| 空间 | 14 | 把饼干盒上的黑碗放到盘上 | `009` | 通过 | [MP4](https://my.feishu.cn/file/YPzpb3zXToxyJhxdN3zcir6dnnf) | 175.0 | 199,878 | 成功¹ |
| 物体 | 0 | 把牛奶放进篮子 | `010` | 通过 | [MP4](https://my.feishu.cn/file/ZWdZbSfPUoaLuTxniOtcoOLBnhd) | 168.5 | 160,884 | 成功¹ |
| 目标 | 16 | 把奶油奶酪放到碗上 | `011` | 通过 | [MP4](https://my.feishu.cn/file/RDJhbqbaco2Noux6C77c7VBLnHd) | 179.0 | 257,697 | 成功¹ |
| 长程 | 26 | 打开炉子并放上摩卡壶 | `012` | 通过 | [MP4](https://my.feishu.cn/file/Xd0obFpxkoeVpPxELXKcJ7Awnsf) | 351.4 | 1,006,714 | 成功¹ |
| 空间 | 49 | 把木柜上层抽屉里的黑碗放到盘上 | `013` | 通过 | [MP4](https://my.feishu.cn/file/RTA3buBO0otqEqxW7mIcRveHnHg) | 201.0 | 306,160 | 成功¹ |
| 物体 | 19 | 把烧烤酱放进篮子 | `014` | 通过 | [MP4](https://my.feishu.cn/file/BWZcbT1vzo37rGxCvk4cx467nbb) | 242.8 | 466,571 | 成功¹ |
| 目标 | 28 | 打开炉子 | `015` | 通过 | [MP4](https://my.feishu.cn/file/MuWVbqjIFo6neYxGhZOcGstZn1K) | 200.9 | 350,619 | 成功¹ |
| 长程 | 27 | 把奶油奶酪盒和黄油放进篮子 | `016` | 通过 | [MP4](https://my.feishu.cn/file/HVdtbRMpXoW4luxicPUc0yyQnBd) | 326.0 | 738,661 | 成功¹ |
| 空间 | 7 | 把烤盅上的黑碗放到盘上 | `017` | 通过 | [MP4](https://my.feishu.cn/file/PCqFbUHYCoQCKxxisgmchAQ9nCe) | 191.8 | 395,446 | 成功¹ |
| 物体 | 2 | 把橙汁放进篮子 | `018` | 通过 | [MP4](https://my.feishu.cn/file/Cqmbbfn11oeXKkxleJgcDFLmnkc) | 163.9 | 213,305 | 成功¹ |
| 目标 | 20 | 把酒瓶放到柜顶 | `019` | 通过 | [MP4](https://my.feishu.cn/file/LkzMbZUidoMpE0xZasfcY9JNnGh) | 227.7 | 390,657 | 成功¹ |
| 长程 | 36 | 把字母汤和奶油奶酪盒放进篮子 | `020` | 失败 | [MP4](https://my.feishu.cn/file/Owp6bdZAloCHZPxcz1vcik96nCc) | 690.7 | 2,657,816 | 失败 |
| 空间 | 7 | 把盘子与烤盅之间的黑碗放到盘上 | `021` | 通过 | [MP4](https://my.feishu.cn/file/XYUqbvP2co8oJkxKrf5cs9ZCndh) | 195.7 | 305,829 | 成功¹ |
| 物体 | 17 | 把沙拉酱放进篮子 | `022` | 通过 | [MP4](https://my.feishu.cn/file/XsJMbKCuioewOCxknh4cHjAwnRf) | 173.3 | 177,865 | 成功¹ |
| 目标 | 9 | 拉开柜子中层抽屉 | `023` | 通过 | [MP4](https://my.feishu.cn/file/JIiWbwf6ro9rVcxqEdKclhZynYb) | 401.3 | 1,106,942 | 成功¹ |
| 长程 | 25 | 把黄白杯放入微波炉并关门 | `024` | 失败 | [MP4](https://my.feishu.cn/file/IQiIb0q8aoGlDqxgKH7c8D1Snrf) | 661.3 | 2,871,239 | 失败 |
| 空间 | 22 | 把烤盅旁的黑碗放到盘上 | `025` | 通过 | [MP4](https://my.feishu.cn/file/M2vKbuWUVoi02OxN8kRccD3InCc) | 223.4 | 356,830 | 成功¹ |
| 物体 | 33 | 把奶油奶酪放进篮子 | `026` | 通过 | [MP4](https://my.feishu.cn/file/FBwgb1L9VowHCAx8Z7bcas30nnR) | 310.6 | 443,676 | 成功¹ |
| 目标 | 16 | 把碗放到炉子上 | `027` | 通过 | [MP4](https://my.feishu.cn/file/XQcbb2Qb7oUIeDxfJ7rcmKD0n4g) | 328.0 | 1,016,397 | 成功¹ |
| 长程 | 4 | 把字母汤和番茄酱放进篮子 | `028` | 通过 | [MP4](https://my.feishu.cn/file/EZ9Cb9gjMoF28Pxecf5c1WlNnLd) | 397.4 | 1,024,319 | 成功¹ |
| 空间 | 30 | 把木柜上的黑碗放到盘上 | `029` | 通过 | [MP4](https://my.feishu.cn/file/VHABbVlUoo2fh4xOk5BcIKz7nUg) | 183.2 | 192,298 | 成功¹ |
| 物体 | 11 | 把番茄沙司放进篮子 | `030` | 通过 | [MP4](https://my.feishu.cn/file/P2TIb5BbOob3jOx7927c32TVnce) | 172.6 | 146,222 | 成功¹ |
| 目标 | 32 | 把碗放到柜顶 | `031` | 通过 | [MP4](https://my.feishu.cn/file/HmmZb7Xrgo0AOKx4bG3ca5Xhn2b) | 192.2 | 364,180 | 成功¹ |
| 长程 | 18 | 把书放到收纳盒后格 | `032` | 失败 | [MP4](https://my.feishu.cn/file/Aj7zbHhTGojAGdxJ4nzcLUXLnPg) | 299.6 | 1,137,284 | 成功 |
| 空间 | 13 | 把盘子旁的黑碗放到盘上 | `033` | 通过 | [MP4](https://my.feishu.cn/file/PxLibLQxpoNBNox5w8DciBA9nVe) | 194.1 | 355,399 | 成功¹ |
| 物体 | 33 | 把黄油放进篮子 | `034` | 通过 | [MP4](https://my.feishu.cn/file/XP7KbtT0poTMLkxDHmGcIywTnMe) | 197.5 | 266,610 | 成功¹ |
| 目标 | 11 | 把酒瓶放到架上 | `035` | 通过 | [MP4](https://my.feishu.cn/file/AjF7b0SLJoDmJXx9krFc9IXbnyh) | 315.8 | 1,358,040 | 成功¹ |
| 长程 | 28 | 把黑碗放入底层抽屉并关上 | `036` | 通过 | [MP4](https://my.feishu.cn/file/ZpPeb9ojro5K8BxOPfuc34wlnIc) | 346.0 | 956,495 | 成功¹ |
| 空间 | 37 | 把桌面中央的黑碗放到盘上 | `037` | 通过 | [MP4](https://my.feishu.cn/file/ValMbaVXuosXFgxRKTUcQGdqnO5) | 202.1 | 244,195 | 成功¹ |
| 物体 | 49 | 把字母汤放进篮子 | `038` | 通过 | [MP4](https://my.feishu.cn/file/Br60bsCYpo8JEqxSABRccKa8nDe) | 300.2 | 979,001 | 成功¹ |
| 目标 | 15 | 把碗放到盘上 | `039` | 通过 | [MP4](https://my.feishu.cn/file/Zky8bqhvgobPkbxnggKcSFX5nFc) | 180.4 | 205,836 | 成功¹ |
| 长程 | 47 | 白杯放在左盘，黄白杯放在右盘 | `040` | 失败 | [MP4](https://my.feishu.cn/file/IPRKbYBMqo9RubxoOwccL77qn8g) | 253.0 | 642,407 | 成功 |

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
<summary>逐题片长、总耗时、Token 和估价</summary>

- **片长**　[录像](../../scripts/libero/render.py)每秒 20 帧，包含初始画面和每个控制步后的画面。40 题平均 46.7 秒。
- **总耗时**　从启动到退出，含环境启动、模型推理、感知、规划和动作执行，不含事后渲染。平均 272.5 秒。两者之差不能当作模型推理用时。

推理请求按服务回执计数。Token 为输入与输出之和，缓存输入已含在输入内。估价不代表实付。

| 编&#8288;号 | 片&#8288;长&#8288;（秒） | 总&#8288;耗&#8288;时&#8288;（秒） | Token | 推&#8288;理&#8288;请&#8288;求 | 图&#8288;像 | 估&#8288;价&nbsp;$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `001` | 24.70 | 191.8 | 377,428 | 17 | 5 | 0.398 |
| `002` | 23.40 | 200.8 | 354,211 | 26 | 8 | 0.316 |
| `003` | 120.60 | 430.7 | 1,278,273 | 71 | 33 | 0.817 |
| `004` | 54.50 | 275.9 | 893,677 | 36 | 14 | 0.656 |
| `005` | 33.45 | 207.7 | 240,309 | 18 | 7 | 0.260 |
| `006` | 21.35 | 170.8 | 183,274 | 15 | 5 | 0.152 |
| `007` | 104.45 | 403.8 | 1,178,049 | 64 | 27 | 0.757 |
| `008` | 65.60 | 371.9 | 1,189,623 | 66 | 25 | 0.774 |
| `009` | 18.85 | 175.0 | 199,878 | 13 | 4 | 0.297 |
| `010` | 23.40 | 168.5 | 160,884 | 13 | 4 | 0.198 |
| `011` | 17.90 | 179.0 | 257,697 | 19 | 7 | 0.265 |
| `012` | 90.60 | 351.4 | 1,006,714 | 62 | 26 | 0.663 |
| `013` | 30.25 | 201.0 | 306,160 | 15 | 6 | 0.340 |
| `014` | 40.40 | 242.8 | 466,571 | 32 | 13 | 0.383 |
| `015` | 32.00 | 200.9 | 350,619 | 24 | 10 | 0.317 |
| `016` | 62.80 | 326.0 | 738,661 | 46 | 19 | 0.540 |
| `017` | 24.05 | 191.8 | 395,446 | 19 | 7 | 0.377 |
| `018` | 21.80 | 163.9 | 213,305 | 12 | 4 | 0.287 |
| `019` | 26.40 | 227.7 | 390,657 | 28 | 11 | 0.348 |
| `020` | 168.05 | 690.7 | 2,657,816 | 119 | 57 | 1.504 |
| `021` | 28.45 | 195.7 | 305,829 | 17 | 6 | 0.322 |
| `022` | 22.10 | 173.3 | 177,865 | 15 | 5 | 0.151 |
| `023` | 52.70 | 401.3 | 1,106,942 | 62 | 27 | 0.741 |
| `024` | 83.20 | 661.3 | 2,871,239 | 90 | 40 | 1.654 |
| `025` | 32.10 | 223.4 | 356,830 | 25 | 10 | 0.329 |
| `026` | 50.55 | 310.6 | 443,676 | 23 | 15 | 0.515 |
| `027` | 72.45 | 328.0 | 1,016,397 | 42 | 18 | 0.706 |
| `028` | 96.15 | 397.4 | 1,024,319 | 58 | 25 | 0.690 |
| `029` | 25.05 | 183.2 | 192,298 | 16 | 6 | 0.211 |
| `030` | 24.25 | 172.6 | 146,222 | 12 | 5 | 0.188 |
| `031` | 26.80 | 192.2 | 364,180 | 19 | 7 | 0.354 |
| `032` | 44.25 | 299.6 | 1,137,284 | 48 | 19 | 0.783 |
| `033` | 20.20 | 194.1 | 355,399 | 17 | 5 | 0.366 |
| `034` | 22.25 | 197.5 | 266,610 | 20 | 8 | 0.265 |
| `035` | 42.60 | 315.8 | 1,358,040 | 47 | 17 | 0.958 |
| `036` | 55.65 | 346.0 | 956,495 | 54 | 21 | 0.659 |
| `037` | 31.20 | 202.1 | 244,195 | 18 | 7 | 0.253 |
| `038` | 54.20 | 300.2 | 979,001 | 40 | 17 | 0.689 |
| `039` | 26.50 | 180.4 | 205,836 | 17 | 7 | 0.218 |
| `040` | 52.25 | 253.0 | 642,407 | 28 | 10 | 0.517 |

</details>

## 失败分析

按任务指令复核录像后，`020`、`024` 仍为失败，`032`、`040` 计为成功。

| 编&#8288;号 | 人&#8288;工&#8288;复&#8288;核 | 复&#8288;核&#8288;结&#8288;论 | 录&#8288;像&#8288;片&#8288;段 |
| --- | --- | --- | --- |
| `020` | 失败 | 扶正了碰倒的篮子，但操作额度耗尽，奶酪盒还在篮外 | 02:33–02:48 |
| `024` | 失败 | 杯&#8288;柄&#8288;没&#8288;抓&#8288;稳&#8288;，&#8288;杯&#8288;子&#8288;侧&#8288;翻，未能放入微波炉 | 00:10–00:52 |
| `032` | 成功 | 书已放入后格，复核认为高度判据过严 | 00:36–00:44 |
| `040` | 成功 | 两只杯子都放对了盘子，复核认为中心偏移判据过严 | 00:48–00:52 |

<details>
<summary>020 · 把字母汤和奶油奶酪盒放进篮子</summary>

> put both the alphabet soup and the cream cheese box in the basket

**人工复核为失败。** 汤罐已入篮。抓取奶酪盒时夹爪碰倒了篮子，随后又将它扶正。这次纠错值得肯定。最终 128 次内部操作额度用尽，奶酪盒仍在篮外。

视频 00:23–00:42、02:33–02:48 · 3,360 个控制步

</details>

<details>
<summary>024 · 把黄白杯放入微波炉并关门</summary>

> put the yellow and white mug in the microwave and close it

**人工复核为失败。** 夹爪没抓稳杯柄。第 44 项操作向炉内送杯时，300 步后仍未到达预定位置。杯子随后侧翻，最终留在炉外，炉门也没有关上。

视频 00:10–00:52、01:12–01:23 · 1,663 个控制步

</details>

<details>
<summary>032 · 把书放到收纳盒后格</summary>

> pick up the book and place it in the back compartment of the caddy

**人工复核为成功。** 夹爪松开并退让后，书仍直立在后格内。逐步回放确认书与收纳盒接触，但环境采用的参考点超出高度上限 3.48 毫米，因此判为失败。

视频 00:36–00:44 · 884 个控制步

</details>

<details>
<summary>040 · 白杯放在左盘，黄白杯放在右盘</summary>

> put the white mug on the left plate and put the yellow and white mug on the right plate

**人工复核为成功。** 白杯在左盘，黄白杯在右盘。回放确认两只杯子都接触了对应的盘子。环境要求杯子中心距盘心小于 30 毫米，左杯偏移 19.2 毫米，右杯偏移 33.8 毫米，因此判为失败。

视频 00:20–00:24、00:48–00:52 · 1,044 个控制步

</details>

## 同类项目

Roz 在 LIBERO-PRO 基础场景中每题只测一个初态。下列项目使用标准 LIBERO 或额外扰动，任务、初态和预算不同，成功率仅供参考。

Roz 原判通过 36 题。人工只复核未通过的 4 题，确认其中 2 题符合指令，合计 **38/40（95.0%）**。复核结果仅供参考。

### VLA · 视觉语言动作模型

这类模型根据图像和指令直接预测动作。右侧三列均为标准 LIBERO 的微调成绩。

| 任&#8288;务&#8288;类&#8288;型 | Roz&nbsp;原&#8288;判&#8288;（PRO&nbsp;基&#8288;础） | Roz&nbsp;复&#8288;核&#8288;后 | OpenVLA | π₀.₅ | OpenVLA-&#8288;OFT |
| --- | ---: | ---: | ---: | ---: | ---: |
| 空&#8288;间 | 10/10&#8288;（100.0%） | 10/10&#8288;（100.0%） | 84.7% | 98.8% | 97.6% |
| 物&#8288;体 | 10/10&#8288;（100.0%） | 10/10&#8288;（100.0%） | 88.4% | 98.2% | 98.4% |
| 目&#8288;标 | 10/10&#8288;（100.0%） | 10/10&#8288;（100.0%） | 79.2% | 98.0% | 97.9% |
| 长&#8288;程 | 6/10&#8288;（60.0%） | 8/10&#8288;（80.0%） | 53.7% | 92.4% | 94.5% |
| **总&#8288;体** | **36/40&#8288;（90.0%）** | **38/40&#8288;（95.0%）** | **76.5%** | **96.85%** | **97.1%** |

- [OpenVLA](https://arxiv.org/abs/2406.09246) 把机械臂的位移、旋转和夹爪动作编码为离散符号，逐个生成。
- [π₀.₅](https://arxiv.org/abs/2504.16054) 用多种机器人的数据联合学习子任务和动作。表中采用 [openpi 微调 3 万步的官方结果](https://github.com/Physical-Intelligence/openpi/blob/main/examples/libero/README.md#results)。
- [OpenVLA-OFT](https://github.com/moojink/openvla-oft) 基于 OpenVLA 并行预测接下来 8 步的连续动作。[论文表 I](https://arxiv.org/html/2502.19645v1#S5.T1)列出 OpenVLA 和 OFT 的成绩，OFT 每题测 50 次。

### RUA · 机器人智能体

智能体通过工具或程序控制机器人。下表只列未额外训练智能体的设置。

表格可左右滑动。复核列的“—”表示未找到同批次的人工复核结果。

| 方&#8288;法 | 基&#8288;模 | 最&#8288;早&#8288;发&#8288;布&#8288;时&#8288;间 | 原&#8288;判&#8288;成&#8288;功&#8288;率 | 复&#8288;核&#8288;后&#8288;成&#8288;功&#8288;率 | 仿&#8288;真&#8288;特&#8288;权 | 任&#8288;务&#8288;先&#8288;验 | 平&#8288;均&#8288;输&#8288;入&nbsp;Token | 平&#8288;均&#8288;耗&#8288;时 | 评&#8288;测&#8288;范&#8288;围 |
| --- | --- | --- | ---: | ---: | :---: | :---: | ---: | ---: | --- |
| [Roz](#逐题结果) | GPT-&#8288;6.3&nbsp;Astra&#8288;（medium） | 2026-&#8288;12-&#8288;31&#8288;（计&#8288;划） | 90.0% | 95.0% | ✗ | ✗ | 673,070 | 272.5&nbsp;秒 | 40&nbsp;题&#8288;各&nbsp;1&nbsp;个&#8288;基&#8288;础&#8288;初&#8288;态 |
| [OpenRUA](https://arxiv.org/html/2610.02459v1#S4.T1.st2) | Claude&nbsp;Opus&nbsp;5&#8288;（high） | [2026-09-14](https://github.com/terminalworld/OpenRUA/releases/tag/v0.0.7) | 87.0% | — | ✗ | ✗ | 未&#8288;报&#8288;告 | 未&#8288;报&#8288;告 | 40&nbsp;题&nbsp;×&nbsp;2&nbsp;种&#8288;扰&#8288;动&nbsp;×&nbsp;10&nbsp;个&#8288;初&#8288;态 |
| [RPent](https://arxiv.org/html/2610.01939v2#S3.T3) | GPT-&#8288;6&nbsp;Astra&#8288;（high） | [2026-07-09](https://arxiv.org/abs/2607.08448v1) | 74.0% | — | ✓ | ✗ | 约&nbsp;943,000 | 未&#8288;报&#8288;告 | 40&nbsp;道&#8288;扰&#8288;动&#8288;题&nbsp;×&nbsp;5&nbsp;个&#8288;种&#8288;子 |
| [PyRUA-&#8288;Lean](https://arxiv.org/html/2610.01939v2#S3.T3) | GPT-&#8288;6&nbsp;Astra&#8288;（high） | [2026-10-01](https://arxiv.org/abs/2610.01939v1) | 82.0% | — | ✓ | ✗ | 约&nbsp;290,000 | 未&#8288;报&#8288;告 | 与&nbsp;RPent&nbsp;同&#8288;题、&#8288;同&#8288;种&#8288;子 |

**信息来源**　✓ 可用，✗ 未接入，— 该版本资料不足。按执行时模型、工具和规划器可获得的信息标注。

- [仿真特权](../development/information-access.md#不可用信息)包括场景真值、仿真地图和可查询的成功标志。只在后台计分不算。
- **任务先验**包括指令之外的同题示范、判据、记忆和专用程序。通用模型权重和本轮自行积累的记录不算。

这些标记说明信息能否被使用，不能单独解释成功率差异。

基模后的 `medium` 和 `high` 是推理强度。Roz 填计划首发日，其他项目取最早可核实的论文或公告。Roz 的输入含缓存，40 回合平均总量为 674,758 Token。

RPent 和 PyRUA-Lean 取[同一组消融实验](https://arxiv.org/html/2610.01939v2#S3.T3)，各测 200 回合，均关闭 VLA 和操作指南。[输入量](https://arxiv.org/html/2610.01939v2#A5)只统计双方都成功的回合，无法直接与 Roz 比较。两者的信息来源按公开接口标注。

- **Roz** 用 RGB-D、相机标定和夹爪反馈定位、抓放，未接入仿真特权和同题先验。
- [OpenRUA](https://github.com/terminalworld/OpenRUA) 通过 ROS 2 读传感器并写程序。[公开协议](https://arxiv.org/html/2610.02459v1#A3.SS4.SSS2)不读仿真判据，也不带同题经验。[论文表 11](https://arxiv.org/html/2610.02459v1#A6.T11)仅报告长程组每轮输出 Token 的中位数。
- [RPent](https://github.com/RLinf/RPent) 逐步调用工具。仿真特权是环境返回的[成功标志 `terminated`](https://github.com/RLinf/RPent/blob/c2889077e36d47714245a81f04c0f5759c155001/robots/libero/prompts/evaluate.py#L106-L119)，未加载同题指南。
- [PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean) 用 Python 串联多步操作。仿真特权是可读的[成功标志 `robo.done`](https://dagroup-pku.github.io/PyRUA-Lean/docs/robots/libero/)，本次对照关闭同题指南。

[RPent 官方另测](https://rpent.readthedocs.io/en/stable/rst_source/leaderboard/performance.html#native-libero-pro)使用 GPT-6 Astra（`low`），启用 π₀.₅ 和预先积累的记忆，成功率为 741/800（92.63%），[平均耗时 412.14 秒](https://rpent.readthedocs.io/en/stable/rst_source/leaderboard/time-token-costs.html#native-costs-libero-pro)。该耗时不适用于表中 74.0% 的配置。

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
