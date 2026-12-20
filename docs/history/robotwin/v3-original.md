> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# RoboTwin 2.0 · V3 原始提交 Clean 独立复测

2026-12-19 · [运行版本](https://github.com/AlvinAi96/Roz/commit/5ffd8c39b779b6f6058ad13e1034bb1b82270d30) · [V3 基线](clean-01-v3.md) · [V4 同题结果](v4-formal.md) · [逐题数据与哈希](dual-arm/v3-original/runs.json)

本轮在独立 Git 工作树中直接检出首轮 V3 运行提交 5ffd8c3，启动时核实控制、感知和模型接口的模块路径。[上次回退复测](v3-repeat.md)使用 8c2ef80，两个提交的 src 和 tests 目录树相同。

每题从头执行一次，固定 demo_clean、seed 2、Aloha-AgileX、GPT-6.3 Astra medium 和 SAM 3。最多 32 次工具调用，在线预算 480 秒，另受各任务原生步数上限约束。每题独立进程和模型会话，允许回合内观察后调整动作。未从检查点恢复、未补跑、未择优，开发记录不计分。按仓库任务清单顺序分组。

第一批为已用于开发的第 1–10 题。按本次评测前确定的规则，直接评测冻结版，第一批原生 PASS 至少 8 题才启动第 11–20 题。只统计完整并通过核验的原生 PASS。单种子试跑无法代表多种子稳定性，也不等同于官方排行榜评测。

| 批次 | 原生通过 | FAIL | UNKNOWN | 平均秒/题 | 平均 Token/题 |
|---|---:|---:|---:|---:|---:|
| V3 首轮 · 01–10 | 8/10（80%） | 2 | 0 | 123.06 | 704,370 |
| V4 · 01–10 | 5/10（50%） | 5 | 0 | 137.09 | 617,402 |
| V3 回退复测 · 01–10 | 5/10（50%） | 5 | 0 | 163.43 | 706,806 |
| V3 原始提交复测 · 01–10 | 7/10（70%） | 3 | 0 | 132.91 | 697,352 |

每题耗时从初始化计到模型客户端关闭，按任务取算术平均，未除以并发数。Token 为会话回执总量，包含缓存输入。最多四题并行。第 1 批墙钟时间 431.4 秒。

| 题号 | 任务 | V3 首轮 | V4 | V3 回退复测 | V3 本轮 | 秒 | Token | 调用 | 动作步 | 观测 |
|---:|---|---|---|---|---|---:|---:|---:|---:|---|
| 01 | 双手抓住滚筒 | PASS | PASS | PASS | PASS | 77.49 | 286,342 | 11 | 20 | [首帧](dual-arm/v3-original/01-start.png) · [末帧](dual-arm/v3-original/01-end.png) |
| 02 | 双手抬锅 | PASS | PASS | PASS | PASS | 108.63 | 583,611 | 15 | 24 | [首帧](dual-arm/v3-original/02-start.png) · [末帧](dual-arm/v3-original/02-end.png) |
| 03 | 同时各拿起一瓶 | PASS | FAIL | FAIL | PASS | 103.07 | 132,394 | 13 | 32 | [首帧](dual-arm/v3-original/03-start.png) · [末帧](dual-arm/v3-original/03-end.png) |
| 04 | 同时拿起两个不同的瓶子 | PASS | FAIL | FAIL | FAIL | 85.44 | 318,027 | 13 | 22 | [首帧](dual-arm/v3-original/04-start.png) · [末帧](dual-arm/v3-original/04-end.png) |
| 05 | 分别拿起汉堡和薯条并放到托盘上 | PASS | PASS | PASS | PASS | 110.59 | 186,279 | 17 | 35 | [首帧](dual-arm/v3-original/05-start.png) · [末帧](dual-arm/v3-original/05-end.png) |
| 06 | 双手各拿一罐并放入塑料盒 | PASS | PASS | PASS | PASS | 136.24 | 1,313,304 | 22 | 63 | [首帧](dual-arm/v3-original/06-start.png) · [末帧](dual-arm/v3-original/06-end.png) |
| 07 | 双手拿鞋放入鞋盒，鞋尖朝左 | FAIL | FAIL | FAIL | FAIL | 187.46 | 813,850 | 30 | 103 | [首帧](dual-arm/v3-original/07-start.png) · [末帧](dual-arm/v3-original/07-end.png) |
| 08 | 左手抓红块，交给右手放到蓝垫上 | PASS | FAIL | FAIL | PASS | 156.73 | 1,351,812 | 23 | 89 | [首帧](dual-arm/v3-original/08-start.png) · [末帧](dual-arm/v3-original/08-end.png) |
| 09 | 一只手拿起麦克风并交给另一只手 | PASS | PASS | PASS | PASS | 156.6 | 612,975 | 24 | 58 | [首帧](dual-arm/v3-original/09-start.png) · [末帧](dual-arm/v3-original/09-end.png) |
| 10 | 左手转杯并放到中间，右手将杯挂到架上 | FAIL | FAIL | FAIL | FAIL | 206.85 | 1,374,926 | 32 | 90 | [首帧](dual-arm/v3-original/10-start.png) · [末帧](dual-arm/v3-original/10-end.png) |

## 本轮结论

**原生通过 7/10，未达到 8/10，未启动第 11–20 题。** 相比上次回退复测，普通双瓶和积木交接恢复通过。与首轮 V3 相比，异型双瓶由通过变为失败。

- 第 03 题两手末端最终水平位置与 V3 首轮分别相差约 9.9 和 4.1 毫米。第 04 题末帧两瓶已被提起，结束位置与首轮差异较大。末端位置只用于轨迹对照，不能代替物体判定。
- 第 07 题末帧两只鞋都在盒中、鞋尖朝左，仍记原生 FAIL。第 10 题未能挂住杯子，末帧杯子位于桌面上。

| 异型双瓶 | 双鞋入盒 | 挂杯子 |
|---|---|---|
| ![异型双瓶](dual-arm/v3-original/04-end.png) | ![双鞋入盒](dual-arm/v3-original/07-end.png) | ![挂杯子](dual-arm/v3-original/10-end.png) |

已核验十个不同的模型会话、原始任务指令、模型配置、逐步动作、工具回执和原生终局记录。逐题与此前三轮的首帧比对，RGB 平均绝对差均为零。两次直接运行 5ffd8c3 分别得到 8/10 和 7/10，说明相同代码、种子和初始画面不能保证在线决策及结果一致。不能据此将差异归因于工作目录或版本号。
