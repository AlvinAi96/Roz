# RoboTwin

[实验总览](README.md) · [环境与运行](../../scripts/robotwin/README.md) · [基准实现](../../src/roz/benchmarks/robotwin/README.md)

## 基准介绍

两只机械臂共同搬运、交接物品或完成需要配合的操作。

[项目](https://robotwin-platform.github.io/) · [源码](https://github.com/RoboTwin-Platform/RoboTwin) · [榜单](https://robotwin-platform.github.io/leaderboard)

| 项目 | 说明 |
|---|---|
| 硬件平台 | Aloha-AgileX 双臂，各带一个夹爪 |
| 仿真环境 | RoboTwin 2.0，SAPIEN 3.0.0b1，`demo_clean` |
| 可用观测 | 头部 RGB-D 相机、标定、双臂关节和夹爪反馈 |
| 任务规模 | 50 项双臂任务。下表按动作分为六组，分组仅方便查找 |

## 评测方法

**官方评测**　[官方榜单](https://robotwin-platform.github.io/leaderboard)指定 Aloha-AgileX 每题 50 条 Clean 训练示范，在 Clean 和 Randomized 条件下每题分别评测 100 次。

**Roz 评测**　50 题各跑 1 次，只用 Clean 场景。

- **初态**　每题从 2 开始。仅在原生初始化抛出 `UnStableError` 时顺延，最多检查 50 个种子。记录跳过的种子和实际使用值。
- **上限**　模型会话 480 秒，外层请求和内部操作各 32 次，控制步上限沿用各题配置。
- **判分**　模型结束或步数用尽后，宿主读取[原生判定](../../src/roz/benchmarks/robotwin/backend.py)。闹钟、铃和订书机另记瞬时触发，策略看不到此记录。

训练条件、场景覆盖和样本量与榜单不同。一次成功无法估计随机场景成功率，结果仅供参考。

[任务清单](../../configs/robotwin/tasks.json) · [预算与初态](../../configs/robotwin/run.json) · [允许的工具](../../configs/robotwin/tools.json)

## 任务清单

以下为锁定的评测计划。编号链接到任务配置。中文简写只供查阅，正式回合使用环境提供的原始指令。

| 编号 | 任务类型 | 任务指令简写 | 起始种子 |
|---|---|---|---|
| [001](../../configs/robotwin/tasks.json#L3) | 抓取抬升 | 双手抓住滚筒 | 2 |
| [002](../../configs/robotwin/tasks.json#L4) | 抓取抬升 | 双手抬起锅 | 2 |
| [003](../../configs/robotwin/tasks.json#L5) | 抓取抬升 | 两臂同时各拿一瓶 | 2 |
| [004](../../configs/robotwin/tasks.json#L6) | 抓取抬升 | 两臂同时拿起两种不同的瓶子 | 2 |
| [005](../../configs/robotwin/tasks.json#L7) | 协作与交接 | 同时拿起汉堡和薯条并放上托盘 | 2 |
| [006](../../configs/robotwin/tasks.json#L8) | 协作与交接 | 把两个罐子分放到塑料盒中 | 2 |
| [007](../../configs/robotwin/tasks.json#L9) | 协作与交接 | 把两只鞋鞋尖朝左放入鞋盒 | 2 |
| [008](../../configs/robotwin/tasks.json#L10) | 协作与交接 | 左手抓红块，交给右手放到蓝垫 | 2 |
| [009](../../configs/robotwin/tasks.json#L11) | 协作与交接 | 把麦克风从一只手递给另一只手 | 2 |
| [010](../../configs/robotwin/tasks.json#L12) | 协作与交接 | 转动杯子，换手挂杯 | 2 |
| [011](../../configs/robotwin/tasks.json#L13) | 协作与交接 | 一手端锅，另一手放面包 | 2 |
| [012](../../configs/robotwin/tasks.json#L14) | 协作与交接 | 把罐子放进篮子并换手提篮 | 2 |
| [013](../../configs/robotwin/tasks.json#L15) | 协作与交接 | 把目标物放入篮子并换手提篮 | 2 |
| [014](../../configs/robotwin/tasks.json#L16) | 协作与交接 | 一手持物，另一手拉开抽屉再放入 | 2 |
| [015](../../configs/robotwin/tasks.json#L17) | 协作与交接 | 分别拿起扫码器和物品并扫码 | 2 |
| [016](../../configs/robotwin/tasks.json#L18) | 排列与堆叠 | 按红绿蓝顺序从左到右排列积木 | 2 |
| [017](../../configs/robotwin/tasks.json#L19) | 排列与堆叠 | 按尺寸从大到小排列积木 | 2 |
| [018](../../configs/robotwin/tasks.json#L20) | 排列与堆叠 | 叠两块积木 | 2 |
| [019](../../configs/robotwin/tasks.json#L21) | 排列与堆叠 | 按红绿蓝顺序叠三块积木 | 2 |
| [020](../../configs/robotwin/tasks.json#L22) | 排列与堆叠 | 叠两个碗 | 2 |
| [021](../../configs/robotwin/tasks.json#L23) | 排列与堆叠 | 叠三个碗 | 2 |
| [022](../../configs/robotwin/tasks.json#L24) | 按压与开合 | 按闹钟顶部按钮 | 2 |
| [023](../../configs/robotwin/tasks.json#L25) | 按压与开合 | 按铃 | 2 |
| [024](../../configs/robotwin/tasks.json#L26) | 按压与开合 | 按压订书机 | 2 |
| [025](../../configs/robotwin/tasks.json#L27) | 按压与开合 | 按开关 | 2 |
| [026](../../configs/robotwin/tasks.json#L28) | 按压与开合 | 打开笔记本电脑 | 2 |
| [027](../../configs/robotwin/tasks.json#L29) | 按压与开合 | 打开微波炉门 | 2 |
| [028](../../configs/robotwin/tasks.json#L30) | 姿态与工具 | 提起瓶子并让瓶口朝上 | 2 |
| [029](../../configs/robotwin/tasks.json#L31) | 姿态与工具 | 用锤子敲击积木 | 2 |
| [030](../../configs/robotwin/tasks.json#L32) | 姿态与工具 | 把小桶里的球倒进大桶 | 2 |
| [031](../../configs/robotwin/tasks.json#L33) | 姿态与工具 | 转动二维码牌使其朝向机器人 | 2 |
| [032](../../configs/robotwin/tasks.json#L34) | 姿态与工具 | 摇晃瓶子 | 2 |
| [033](../../configs/robotwin/tasks.json#L35) | 姿态与工具 | 水平摇晃瓶子 | 2 |
| [034](../../configs/robotwin/tasks.json#L36) | 姿态与工具 | 在指定色垫上盖章 | 2 |
| [035](../../configs/robotwin/tasks.json#L37) | 移动与放置 | 把罐子移到锅旁 | 2 |
| [036](../../configs/robotwin/tasks.json#L38) | 移动与放置 | 把药瓶放到垫子上 | 2 |
| [037](../../configs/robotwin/tasks.json#L39) | 移动与放置 | 把扑克牌移出桌面 | 2 |
| [038](../../configs/robotwin/tasks.json#L40) | 移动与放置 | 把订书机放到色垫上 | 2 |
| [039](../../configs/robotwin/tasks.json#L41) | 移动与放置 | 把 A 放到 B 左侧 | 2 |
| [040](../../configs/robotwin/tasks.json#L42) | 移动与放置 | 把 A 放到 B 右侧 | 2 |
| [041](../../configs/robotwin/tasks.json#L43) | 移动与放置 | 把所有面包放入篮子 | 2 |
| [042](../../configs/robotwin/tasks.json#L44) | 移动与放置 | 把容器放到盘子上 | 2 |
| [043](../../configs/robotwin/tasks.json#L45) | 移动与放置 | 把空杯放到杯垫上 | 2 |
| [044](../../configs/robotwin/tasks.json#L46) | 移动与放置 | 把风扇朝向机器人放到色垫上 | 2 |
| [045](../../configs/robotwin/tasks.json#L47) | 移动与放置 | 把鼠标放到色垫上 | 2 |
| [046](../../configs/robotwin/tasks.json#L48) | 移动与放置 | 把物品放到秤上 | 2 |
| [047](../../configs/robotwin/tasks.json#L49) | 移动与放置 | 把物品放到支架上 | 2 |
| [048](../../configs/robotwin/tasks.json#L50) | 移动与放置 | 把手机放到手机架上 | 2 |
| [049](../../configs/robotwin/tasks.json#L51) | 移动与放置 | 把鞋放到垫子上 | 2 |
| [050](../../configs/robotwin/tasks.json#L52) | 移动与放置 | 把瓶子放进桌子左侧垃圾桶 | 2 |

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

**使用工具和程序的智能体**　[PyRUA-Lean 表 2、3](https://arxiv.org/html/2610.01939v1)用 GPT-6 Astra high 测了 50 题，每题 5 个种子。下表是 250 回合的成功率。

| 允许的能力 | RPent 工具调用 | PyRUA-Lean 程序 |
|---|---:|---:|
| LingBot-VLA 和操作指南 | 60.0% | 69.2% |
| 去掉这两项 | 60.4% | 66.4% |

[开源实现](https://github.com/DAGroup-PKU/PyRUA-Lean)的论文仅在双方都成功的回合比较输入 Token。Roz 同时开放工具和受限程序，每题一次，用量含失败回合和输出 Token。

**模仿学习和 VLA**　[官方榜单](https://robotwin-platform.github.io/leaderboard.html)的 [2026-12-02 数据](https://robotwin-platform.github.io/data/robotwin_leaderboard.json)。每题 50 条 Clean 示范。50 题在两种场景下各测 100 次。下列方法均未标记需要深度输入，Roz 使用头部 RGB-D，只测 Clean。

| 方法 | 训练 | Clean | Randomized |
|---|---|---:|---:|
| ACT | 每题微调 | 29.74% | 1.74% |
| DP | 每题微调 | 28.04% | 0.64% |
| RDT | 每题微调 | 34.50% | 13.72% |
| π0 | 每题微调 | 46.42% | 16.34% |
| π0.5 | 多任务联合 | 70.66% | 46.00% |
| [X-VLA](https://github.com/2toinf/X-VLA) | 多任务联合 | 67.96% | 20.95% |
| GigaBrain-0.7 | 多任务联合 | 66.80% | 67.92% |
| Noe-0-Preview | 多任务联合 | 94.30% | 87.44% |

[基准论文表 6](https://arxiv.org/html/2506.18088v1)另列 13 题抽样结果，Easy 下 ACT 为 9.4%、DP 为 35.1%、RDT 为 47.8%、π₀ 为 64.9%。

## 复现

按[安装说明](../../scripts/robotwin/README.md)启动 SAM 3，在 RoboTwin 工作目录执行。按[清单](../../configs/robotwin/tasks.json)替换题名和输出目录。

```bash
export ROZ_POLICY_MODE=hybrid
python "$ROZ_ROOT/scripts/robotwin/run.py" grab_roller "$WORK/example" --seed 2
python "$ROZ_ROOT/scripts/robotwin/replay.py" --run "$WORK/example" --video-dir "$WORK/review"
```
