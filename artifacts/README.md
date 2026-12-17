# 当前验收产物

| 想看什么 | 入口 |
|---|---|
| LIBERO-PRO 40 题 | [逐题成绩、前后对照图与复现步骤](acceptance/libero-pro-40.md) |
| 四套 LIBERO 双相机视频 | [四例演示](demos/four-suite/index.html) · [逐例结果与复核](acceptance/four-suite.md) · [结构化结果](demos/four-suite/cases.json) |
| 上轮三例与蓝罐修复 | [上轮逐例验收](acceptance/README.md) · [上轮三例视频](demos/index.html) |
| 同卡部署、VLA 和技能入库 | [吞吐与封存](development/libero-throughput.md) · [VLA 复核](development/vla-control.md) · [技能入库](development/skill-admission.md) |

## 查看后台过程

在保存了完整封存批次的机器上，用一条命令打开批次首页。

```sh
roz view --plan /path/to/batch/plan.json --demos artifacts/demos --port 0
```

复制命令输出的 `viewer` 网址到浏览器。打开任一用例，双视角视频、阶段、程序和诊断在同一张页面。可按录制动作步定位，也可展开原始图像、深度和点云。工具统计提供次数与计时排序。见[回放阅读指南](../docs/replay.md)。

本次四例使用 `--demos artifacts/demos/four-suite`。页面的 `/api/execution` 可按用例获取计划标题、提交记录和实际前后条件。批次的完整封存和逐步运行记录存放于实验机器。

每段 MP4 从该例已经封存的动作离线重渲染，每个确认动作取一组主相机和腕部画面。配套 JSON 记录视频摘要、动作步数和对应封存结果。生成时核对关节、末端、夹爪及 LIBERO 原生终局。视频省略 Agent 推理和工具等候时间，耗时以验收记录为准。复现入口见 [视频渲染脚本](../scripts/render_evaluation_video.py)。
