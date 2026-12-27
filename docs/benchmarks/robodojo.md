# RoboDojo

[实验总览](README.md) · [环境与运行](../../scripts/robodojo/README.md) · [基准实现](../../src/roz/benchmarks/robodojo/README.md)

## 基准介绍

桌面双臂机器人需要完成折衣、拧螺母、整理桌面、记住并复现顺序等任务。

[项目](https://github.com/RoboDojo-Benchmark/RoboDojo) · [论文](https://arxiv.org/html/2607.04434v1) · [评测规则](https://robodojo-benchmark.com/leaderboard/protocol)

| 项目 | 说明 |
|---|---|
| 硬件平台 | ARX X5 双臂，关节控制 |
| 仿真环境 | Isaac Sim 6.0.0.1，使用[兼容补丁](../../scripts/robodojo/README.md) |
| 可用观测 | 头部和左右腕部 RGB 图像、标定与关节反馈。空间位置由多视角像素三角测量得到 |
| 任务规模 | 官方仿真共 42 题。泛化 12、精细操作 8、长程 8、记忆 6、开放任务 8 |

## 评测方法

**官方评测**　[Agent Track](https://robodojo-benchmark.com/leaderboard/agent-rule)只计前四类，按类等权。只要求一个评测种子，仍要覆盖公开布局并由官方用隐藏布局复核。[原论文第 5 节](https://arxiv.org/html/2607.04434v1)另含开放任务，五类等权，每题测 50 次，泛化类含常规和随机场景各 25 次。

**Roz 评测**　覆盖 Agent Track 全部 34 题（12 + 8 + 8 + 6），每题只测一个固定布局，执行一次。8 道开放任务不计入该赛道。

- **初态**　所有回合固定种子 0、布局 0。`align_blocks` 只做自检。
- **上限**　外层请求和内部操作各 250 次，每段最多 20 个控制步，模型会话 1,800 秒。
- **判分**　取上游 `success` 判断成败，部分进度 `score` 单列。主指标按 34 题等权，另报四类等权均值。见[核验入口](../../scripts/robodojo/run.py)。

**仅供工程参考。** [规则第 3 节](https://robodojo-benchmark.com/leaderboard/agent-rule)禁止根据本地或官方布局的试跑反馈迭代参赛方案。开发时用过折衣、烤面包和装箱的回放来改进通用夹爪与路径控制。正式测试前已固定执行代码，但开发过程不符合参榜限制，也未做隐藏布局核验。

[任务清单](../../configs/robodojo/tasks.json) · [预算与初态](../../configs/robodojo/run.json) · [允许的工具](../../configs/robodojo/tools.json)

## 任务清单

以下为锁定的评测计划。编号链接到任务配置。中文简写只供查阅，正式回合使用环境提供的原始指令。

| 编号 | 任务类型 | 任务指令简写 | 种子和布局 |
|---|---|---|---|
| [001](../../configs/robodojo/tasks.json#L3) | 泛化 | 把数字牌排成最大数 | 0 / 0 |
| [002](../../configs/robodojo/tasks.json#L11) | 泛化 | 内折两袖，再把衣摆折向肩线 | 0 / 0 |
| [003](../../configs/robodojo/tasks.json#L19) | 泛化 | 把所有杯子逐个挂上杯架 | 0 / 0 |
| [004](../../configs/robodojo/tasks.json#L27) | 泛化 | 插满面包片，再按下烤面包机 | 0 / 0 |
| [005](../../configs/robodojo/tasks.json#L35) | 泛化 | 按要求把四件物品装入盒中 | 0 / 0 |
| [006](../../configs/robodojo/tasks.json#L43) | 泛化 | 把瓶中液体倒进指定杯子 | 0 / 0 |
| [007](../../configs/robodojo/tasks.json#L51) | 泛化 | 把 T 形块推到灰色标记上并对齐 | 0 / 0 |
| [008](../../configs/robodojo/tasks.json#L59) | 泛化 | 将套娃从左到右按从小到大排好 | 0 / 0 |
| [009](../../configs/robodojo/tasks.json#L67) | 泛化 | 把全部积木堆成稳定的塔 | 0 / 0 |
| [010](../../configs/robodojo/tasks.json#L75) | 泛化 | 将碗正放并逐个套叠 | 0 / 0 |
| [011](../../configs/robodojo/tasks.json#L83) | 泛化 | 先挂好耳机，再把合上的电脑竖放入架 | 0 / 0 |
| [012](../../configs/robodojo/tasks.json#L91) | 泛化 | 用刷子把目标物扫进簸箕 | 0 / 0 |
| [013](../../configs/robodojo/tasks.json#L99) | 精细操作 | 按层搭好支架、木板及三角块 | 0 / 0 |
| [014](../../configs/robodojo/tasks.json#L107) | 精细操作 | 取出硬币并投入储钱罐 | 0 / 0 |
| [015](../../configs/robodojo/tasks.json#L115) | 精细操作 | 按颜色配对并拧紧螺母 | 0 / 0 |
| [016](../../configs/robodojo/tasks.json#L123) | 精细操作 | 把钥匙插到底后顺时针旋转 | 0 / 0 |
| [017](../../configs/robodojo/tasks.json#L131) | 精细操作 | 把所有试管逐根竖直插入架内 | 0 / 0 |
| [018](../../configs/robodojo/tasks.json#L139) | 精细操作 | 从左到右逐键敲击木琴 | 0 / 0 |
| [019](../../configs/robodojo/tasks.json#L147) | 精细操作 | 将充电器完全插入指定插孔 | 0 / 0 |
| [020](../../configs/robodojo/tasks.json#L155) | 精细操作 | 将杯中所有小球倒入花瓶 | 0 / 0 |
| [021](../../configs/robodojo/tasks.json#L163) | 长程 | 按类别把所有物品分篮放置 | 0 / 0 |
| [022](../../configs/robodojo/tasks.json#L171) | 长程 | 把所有鸡蛋放入蛋盒并合盖 | 0 / 0 |
| [023](../../configs/robodojo/tasks.json#L179) | 长程 | 把所有笔按要求放进笔筒 | 0 / 0 |
| [024](../../configs/robodojo/tasks.json#L187) | 长程 | 看对方出牌，翻开匹配的三张牌杠牌 | 0 / 0 |
| [025](../../configs/robodojo/tasks.json#L195) | 长程 | 将闹钟、摆件、鼠标和键盘放到指定位置 | 0 / 0 |
| [026](../../configs/robodojo/tasks.json#L203) | 长程 | 按件数和杆长分组套入积木 | 0 / 0 |
| [027](../../configs/robodojo/tasks.json#L211) | 长程 | 先手下井字棋，轮流落子至棋盘填满 | 0 / 0 |
| [028](../../configs/robodojo/tasks.json#L219) | 长程 | 将全部目标瓶子放进垃圾桶 | 0 / 0 |
| [029](../../configs/robodojo/tasks.json#L227) | 记忆 | 记住颜色，盖杯后按红绿蓝顺序揭开 | 0 / 0 |
| [030](../../configs/robodojo/tasks.json#L235) | 记忆 | 观察并记住示范顺序，再依次分拣 | 0 / 0 |
| [031](../../configs/robodojo/tasks.json#L243) | 记忆 | 记住首件物体，抓取传送带上后续同款 | 0 / 0 |
| [032](../../configs/robodojo/tasks.json#L251) | 记忆 | 按数字卡要求的次数按下各按钮 | 0 / 0 |
| [033](../../configs/robodojo/tasks.json#L259) | 记忆 | 记住并交换两个 T 形块的位姿 | 0 / 0 |
| [034](../../configs/robodojo/tasks.json#L267) | 记忆 | 借助空垫交换两块积木 | 0 / 0 |

## 同类项目

下列数据来自论文、项目仓库或官方榜单，核对日期为 2026-12-27。训练、输入和采样方式有差异，仅供参考。

**仿真 Agent 赛道**　[官方榜单](https://robodojo-benchmark.com/leaderboard)的 [2026-12-21 数据](https://robodojo-benchmark.com/data/leaderboard.generated.json)。泛化、精细操作、长程、记忆四类等权。阅读时看上文的四类等权结果。Roz 每题只跑一个布局，无法代表跨布局表现。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| GPT-6-Astra | 20.36% | 27.63 |
| PyRUA-Lean ※ | 48.37% | 53.94 |
| Riemann-RUA | 54.34% | 62.16 |
| RPent-HarnessVLA ※ | 71.81% | 76.85 |
| PyRUA-REAL ※ | 76.75% | 81.42 |
| HERON-WorldRUA | 82.81% | 85.87 |
| HyperBrain-RSI ※ | 86.13% | 89.70 |

※ 榜单标记了与[现行规则](https://robodojo-benchmark.com/leaderboard/agent-rule)有差异的提交。具体限制因方法而异。这里按仿真赛道原值列示，未按观测或先验权限做排名。

**五类等权，含开放任务**　[原论文表 1](https://arxiv.org/html/2607.04434v1)覆盖 42 题。保留论文发表时的数字，列顺序统一为成功率、得分。

| 方法 | 成功率 | 得分 / 100 |
|---|---:|---:|
| OpenVLA-OFT | 0.02% | 0.21 |
| π₀.₅ | 6.91% | 11.41 |
| Hy-Embodied-0.5-VLA | 8.80% | 13.07 |

[PyRUA-Lean 项目中的官方复测](https://github.com/DAGroup-PKU/PyRUA-Lean/blob/main/integrations/xpolicylab/evaluation/robodojo_summary_official.md)用种子 3 测了 42 题。计入开放任务后为 50.35%、55.26 分。上表 Agent 赛道只取四类，因此同一方法显示为 48.37%、53.94 分。

## 复现

按[环境准备](../../scripts/robodojo/README.md)固定资产与依赖，完成 `prepare`。先检查第 1 题，再按[清单](../../configs/robodojo/tasks.json)执行至第 34 题。同一工作目录顺序执行。

```bash
export ROZ_POLICY_MODE=hybrid
"$PY" -B "$RUN" smoke
"$PY" -B "$RUN" run --task 1
"$PY" -B "$RUN" summary
```
