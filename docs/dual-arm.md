# Roz 双臂开发记录

从单臂基线 [a5b6f3b](https://github.com/AlvinAi96/Roz/commit/a5b6f3b) 建立独立工作树和 `feature/dual-arm` 分支。当前目标是在 [RoboTwin 2.0](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5) 上验证在线控制，保留 LIBERO-PRO 的代码、依赖、历史记录与评分口径。

## 与原方案的差异

| 范围 | 原方案 | 本轮实现范围 |
|---|---|---|
| 开发顺序 | 先做 Robosuite 的三个双臂任务 | 直接用 RoboTwin 的 Aloha-AgileX 做开发验证，避免维护两套新控制器 |
| 运行入口 | 一次性抽象通用机器人接口 | 单独的双臂入口和 Python 3.10 环境，单臂 CLI 无需加载 SAPIEN |
| Agent | 共用规划和分段 Python 执行 | 复用 Roz 的 ProductClient 和临时会话。双臂只开放图像、深度测量和同步路点，单臂的提示词和工具保持原样 |
| 运动 | 通用双臂规划、避碰、交接 | 先验证两臂独立目标、同一仿真时钟和夹爪控制。完整避碰与通用交接留待验证 |
| 记录 | 统一回放、恢复和成本统计 | 双臂独立输出目录。不同物理引擎之间不共用快照，也不覆盖单臂成绩 |

## 试跑边界

使用 `demo_clean`、固定种子 0、RGB-D 和机器人自身反馈。先跑 `grab_roller`，原生通过后才增加 `lift_pot`、`pick_dual_bottles`、`click_bell`。前三题考察双臂操作，最后一题考察选择一只手操作时另一只手保持。四题后停止。保留未通过和中断记录。

由模型看图下发动作，禁止读取场景物体真值、专家轨迹或判定条件。以 RoboTwin 的原生动作循环与成功信号计分。固定种子未经过专家筛选，使用深度、在线推理与自定义任务简述，属于工程试跑，不能与[官方榜单](https://robotwin-platform.github.io/leaderboard)直接比较。
