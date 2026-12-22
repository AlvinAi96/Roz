> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# RoboTwin 2.0 · Clean 第 1–10 题

[双臂开发记录](dual-arm.md) · [编号清单](../../robotwin-tasks.md) · [原句、用量和校验值](dual-arm/clean-01/runs.json)

**Clean 第 1–10 题原生通过 3/10，失败 7 题，未判定 0 题。** 每题独立运行一次，平均 142.90 秒，累计 1429.03 秒。平均每题 539,286 Token。

本批用于检查单次执行表现。样本仅覆盖 50 题中的前 10 题，每题只有一个初态，无法估计同一任务多次运行的稳定性。此前开发试跑单独保留。

| 编号 | 任务 | 原生结果 | 动作步 | 调用 | 秒 | Token | 观测 |
|---:|---|---|---:|---:|---:|---:|---|
| 01 | 双手抓滚筒 | FAIL | 8 | 11 | 65.44 | 261,974 | [首帧](dual-arm/clean-01/01-start.png) · [末帧](dual-arm/clean-01/01-end.png) |
| 02 | 双手抬锅 | PASS | 8 | 10 | 84.00 | 236,116 | [首帧](dual-arm/clean-01/02-start.png) · [末帧](dual-arm/clean-01/02-end.png) |
| 03 | 双瓶抓取 | FAIL | 13 | 10 | 75.35 | 236,858 | [首帧](dual-arm/clean-01/03-start.png) · [末帧](dual-arm/clean-01/03-end.png) |
| 04 | 异型双瓶抓取 | FAIL | 18 | 12 | 95.24 | 286,559 | [首帧](dual-arm/clean-01/04-start.png) · [末帧](dual-arm/clean-01/04-end.png) |
| 05 | 汉堡薯条入托盘 | PASS | 32 | 16 | 142.22 | 395,520 | [首帧](dual-arm/clean-01/05-start.png) · [末帧](dual-arm/clean-01/05-end.png) |
| 06 | 双罐入盒 | PASS | 44 | 16 | 114.64 | 397,870 | [首帧](dual-arm/clean-01/06-start.png) · [末帧](dual-arm/clean-01/06-end.png) |
| 07 | 双鞋入盒且鞋尖朝左 | FAIL | 43 | 31 | 233.49 | 839,878 | [首帧](dual-arm/clean-01/07-start.png) · [末帧](dual-arm/clean-01/07-end.png) |
| 08 | 交接积木并放上蓝垫 | FAIL | 78 | 32 | 206.42 | 865,734 | [首帧](dual-arm/clean-01/08-start.png) · [末帧](dual-arm/clean-01/08-end.png) |
| 09 | 交接麦克风 | FAIL | 48 | 29 | 179.87 | 982,518 | [首帧](dual-arm/clean-01/09-start.png) · [末帧](dual-arm/clean-01/09-end.png) |
| 10 | 挂杯子 | FAIL | 50 | 32 | 232.35 | 889,837 | [首帧](dual-arm/clean-01/10-start.png) · [末帧](dual-arm/clean-01/10-end.png) |

## 评测条件

- 2026-12-18，使用 [Roz 43f1e49](https://github.com/AlvinAi96/Roz/commit/43f1e492acb3becbf7c729d5de015a13cab7d2e6) 的双臂控制器和 [RoboTwin 1170211](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5)。环境适配见[双臂开发记录](dual-arm.md)。
- 采用 `demo_clean`，统一使用种子 2，避开调试用的 0 和 1。四路并发，每题独立会话，无重试。每题最多调用工具 32 次，模型会话限时 480 秒。
- `gpt-6.3-astra`，推理强度 medium。模型依据官方 `full_description`、头部相机图像、可见像素深度和机器人本体反馈执行。未提供任务专用解法、仿真隐藏状态或原生评分。
- 会话正常结束且执行过动作时，按 RoboTwin 的 `eval_success` 记录 PASS 或 FAIL。其余情况记为 UNKNOWN，保留在分母中。模型自述和人工观图均不改变成绩。
- 耗时从单题环境初始化起算，到客户端关闭为止，包含模型和控制耗时。累计值为各题相加。Token 来自各会话回执，包含缓存输入。动作步按 14 维关节控制指令计，工具调用还含观察、测量和结束等操作。

## 复核记录

- 第 1、3、4 题模型主动结束并自报抓取成功，原生均为 FAIL。这三题都没有动作拒绝或跟踪中止。双瓶末帧中物体部分位于画面边缘，无法从单帧确认抓取稳定性或判定评分有误。
- 第 7 题左臂目标 6 次超出工作区，另有 2 次跟踪中止。末帧显示只有一只鞋在盒内，另一只仍在盒外。
- 第 8 题有 3 次动作拒绝和 1 次跟踪中止。模型报告交接时积木滑落，末帧中红块仅部分覆盖蓝垫。第 32 次调用为主动结束。
- 第 9 题有 1 次跟踪中止。模型自报完成交接，原生为 FAIL。末帧中右夹爪与麦克风接触，单帧无法核实完整交接过程。
- 第 10 题有 2 次跟踪中止。模型表示无法确认松爪后杯子是否挂稳，末帧中杯子位于画面边缘。
