> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# RoboTwin 2.0 · V3 回退后 Clean 独立复测

2026-12-19 · [运行版本](https://github.com/AlvinAi96/Roz/commit/8c2ef80fe61a1e3c223d2a9f6c2916a400fd6dee) · [V3 基线](clean-01-v3.md) · [V4 同题结果](v4-formal.md) · [逐题数据与哈希](dual-arm/v3-repeat/runs.json)

已将双臂执行与感知恢复到 V3。运行版本的 src 和 tests 目录 Git 树哈希分别与 5ffd8c3 完全相同，V4 的提交与实验报告单独保留。

每题从头执行一次，固定 demo_clean、seed 2、Aloha-AgileX、GPT-6.3 Astra medium 和 SAM 3。最多 32 次工具调用，在线预算 480 秒，另受各任务原生步数上限约束。每题独立进程和模型会话，允许回合内观察后调整动作。未从检查点恢复、未补跑、未择优，开发记录不计分。按仓库任务清单顺序分组。

第一批为已用于开发的第 1–10 题。按本次评测前确定的规则，直接评测冻结版，第一批原生 PASS 至少 8 题才启动第 11–20 题。只统计完整并通过核验的原生 PASS。单种子试跑无法代表多种子稳定性，也不等同于官方排行榜评测。

| 批次 | 原生通过 | FAIL | UNKNOWN | 平均秒/题 | 平均 Token/题 |
|---|---:|---:|---:|---:|---:|
| V3 首轮 · 01–10 | 8/10（80%） | 2 | 0 | 123.06 | 704,370 |
| V4 · 01–10 | 5/10（50%） | 5 | 0 | 137.09 | 617,402 |
| V3 复测 · 01–10 | 5/10（50%） | 5 | 0 | 163.43 | 706,806 |

每题耗时从初始化计到模型客户端关闭，按任务取算术平均，未除以并发数。Token 为会话回执总量，包含缓存输入。最多四题并行。第 1 批墙钟时间 500.4 秒。

| 题号 | 任务 | V3 首轮 | V4 | V3 本轮 | 秒 | Token | 调用 | 动作步 | 观测 |
|---:|---|---|---|---|---:|---:|---:|---:|---|
| 01 | 双手抓住滚筒 | PASS | PASS | PASS | 113.99 | 317,599 | 13 | 21 | [首帧](dual-arm/v3-repeat/01-start.png) · [末帧](dual-arm/v3-repeat/01-end.png) |
| 02 | 双手抬锅 | PASS | PASS | PASS | 114.08 | 289,097 | 12 | 25 | [首帧](dual-arm/v3-repeat/02-start.png) · [末帧](dual-arm/v3-repeat/02-end.png) |
| 03 | 同时各拿起一瓶 | PASS | FAIL | FAIL | 145.35 | 636,617 | 17 | 35 | [首帧](dual-arm/v3-repeat/03-start.png) · [末帧](dual-arm/v3-repeat/03-end.png) |
| 04 | 同时拿起两个不同的瓶子 | PASS | FAIL | FAIL | 116.56 | 509,784 | 15 | 24 | [首帧](dual-arm/v3-repeat/04-start.png) · [末帧](dual-arm/v3-repeat/04-end.png) |
| 05 | 分别拿起汉堡和薯条并放到托盘上 | PASS | PASS | PASS | 177.5 | 552,081 | 21 | 47 | [首帧](dual-arm/v3-repeat/05-start.png) · [末帧](dual-arm/v3-repeat/05-end.png) |
| 06 | 双手各拿一罐并放入塑料盒 | PASS | PASS | PASS | 185.02 | 1,275,860 | 22 | 63 | [首帧](dual-arm/v3-repeat/06-start.png) · [末帧](dual-arm/v3-repeat/06-end.png) |
| 07 | 双手拿鞋放入鞋盒，鞋尖朝左 | FAIL | FAIL | FAIL | 234.29 | 483,537 | 32 | 119 | [首帧](dual-arm/v3-repeat/07-start.png) · [末帧](dual-arm/v3-repeat/07-end.png) |
| 08 | 左手抓红块，交给右手放到蓝垫上 | PASS | FAIL | FAIL | 188.73 | 983,172 | 26 | 74 | [首帧](dual-arm/v3-repeat/08-start.png) · [末帧](dual-arm/v3-repeat/08-end.png) |
| 09 | 一只手拿起麦克风并交给另一只手 | PASS | PASS | PASS | 166.54 | 1,109,040 | 30 | 81 | [首帧](dual-arm/v3-repeat/09-start.png) · [末帧](dual-arm/v3-repeat/09-end.png) |
| 10 | 左手转杯并放到中间，右手将杯挂到架上 | FAIL | FAIL | FAIL | 192.24 | 911,274 | 32 | 89 | [首帧](dual-arm/v3-repeat/10-start.png) · [末帧](dual-arm/v3-repeat/10-end.png) |

## 复测结论

**本轮 5/10，未达到 8/10，第 11–20 题未启动。** 通过和失败的题目与 V4 一致。V3 首轮通过的第 03、04、08 题这次均失败。仅凭 V3 首轮与 V4 的单次差异，无法确定增加工具或延长提示词导致了下降。

对照原 V3 和 V4，十题各自首帧 RGB 像素完全相同。两次 V3 使用相同代码、同一初始种子和相同模型配置，在线决策仍产生了不同动作。未对模型服务端的采样与运行环境做确定性控制。耗时也包含在线服务等待。

- 两道双瓶任务均能看到瓶子被提起，末端位置与原 V3 不同，原生判定失败。
- 双鞋任务末帧可见两只鞋入盒且鞋尖朝左，保留原生 FAIL。积木在桌上，未完成交接和放置。杯子最终位于挂架旁。
- 十个会话标识各不相同，逐题核对原始指令、模型、动作步、工具调用和原生回执，未发现缺失。回退后全量测试通过 330 项，跳过 23 项。

| 双鞋末帧 | 积木末帧 | 挂杯末帧 |
|---|---|---|
| ![双鞋](dual-arm/v3-repeat/07-end.png) | ![积木](dual-arm/v3-repeat/08-end.png) | ![挂杯](dual-arm/v3-repeat/10-end.png) |
