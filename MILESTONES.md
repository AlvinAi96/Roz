# Roz 开发进度

## RoboDojo Agent Track

2026-12-22 · [复现程序](scripts/robodojo/README.md) · [本地实验报告](artifacts/acceptance/robodojo-34/README.md) · [离线回放](artifacts/acceptance/robodojo-34/index.html)。34 题均已取得有效结果，30 题成功，平均 90.00 分。已核验 102 段原片。第 25、28 题中断后补测，使用 Isaac Sim 6 兼容环境。每题一个布局，未进行官方验证。
在原机独立目录还原仿真环境，使用 align_blocks 完成无模型四步自检和三视角录像。基于原生判分、模型用量、执行记录和视频离线复核 34 题。跨机安装与在线全量复跑待验证。

## Roz C 多候选视觉复核

[Roz C 感知修订](https://github.com/AlvinAi96/Roz/commit/518db433da70645cecba8bff7644686f17c2274e) 于 2026-12-18 00:14（北京时间）提交，增加同帧多候选比较和换视角复核。LIBERO-PRO 40 题跨版本合并成绩为 37/40（92.5%），平均每题 371.70 秒。见[逐题结果与复现范围](artifacts/acceptance/libero-pro-40.md)。
