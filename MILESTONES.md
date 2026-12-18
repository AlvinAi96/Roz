# Roz 开发进度

## RoboTwin 双臂试跑（开发分支）

Clean 第 1–10 题原生通过 3/10，失败 7 题，未判定 0 题。 [单回合评测与图证](docs/clean-01.md)

第二批新任务原生 3/4，积木交接、堆叠和双罐入盒通过，异型双瓶未通过。详见[成绩与交接过程](docs/dual-arm.md)和[50 题清单](docs/robotwin-tasks.md)。

首批四个 Clean 固定初态已跑完，原生 3/4。双瓶任务出现关节目标与实际末端位置偏差。随后只复测双瓶，14 步均执行，最大位置误差 4.17 mm，原生仍未通过。见[实现差异、图证及诊断](docs/dual-arm.md)。

## Roz C 多候选视觉复核

[Roz C 感知修订](https://github.com/AlvinAi96/Roz/commit/518db433da70645cecba8bff7644686f17c2274e) 于 2026-12-18 00:14（北京时间）提交，增加同帧多候选比较和换视角复核。LIBERO-PRO 40 题跨版本合并成绩为 37/40（92.5%），平均每题 371.70 秒。见[逐题结果与复现范围](artifacts/acceptance/libero-pro-40.md)。
