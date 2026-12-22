> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# Roz 双臂开发记录

[查看 50 题中文清单、协作类型和步数上限](../../robotwin-tasks.md)

从单臂基线 [a5b6f3b](https://github.com/AlvinAi96/Roz/commit/a5b6f3b) 建立独立工作树和 `feature/dual-arm` 分支。当前目标是在 [RoboTwin 2.0](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5) 上验证在线控制，保留 LIBERO-PRO 的代码、依赖、历史记录与评分口径。

2026-12-19 · [受控释放与方向测量的四题复测](actions-four.md)。四题通过 2 题。加入张爪停留后另测第 50 题为 PASS，与四题结果分开记录。未重跑全套。

2026-12-19 · [持物收回与结束复核的九题复测](review-nine.md)。从头执行 9 个原版失败任务，5 题通过，未重跑全套。

2026-12-19 · [原版 V3 的 RoboTwin Clean 50 题结果](robotwin-clean-50.md)。**原生通过 36/50（72%）** · 13 题失败 · 1 题初始化中断。平均每题 **126.75 秒** · **578,165 Token** · 预估 **$0.54**。耗时与用量按 49 个完整回合计算。

2026-12-19 · [原始 V3 的 Clean 第 21–30 题](clean-03-v3.md)。本批 7 题通过、2 题失败、1 题初始化中断。9 个完整会话平均每题 98.24 秒、338,553 Token。累计通过 22/30（73.3%）。

2026-12-19 · [原始 V3 的 Clean 第 11–20 题](clean-02-v3.md)。本批原生通过 8/10，平均每题 172.73 秒、873,212 Token。前 20 题合计 15/20。当时未启动第 21–30 题。

2026-12-19 · [直接检出原始 V3 的复测](v3-original.md)。Clean 第 1–10 题原生通过 7/10，平均每题 132.91 秒、697,352 Token。当时未启动第二批。

2026-12-19 · [回退 V3 后的独立复测](v3-repeat.md)。Clean 第 1–10 题通过 5/10，平均每题 163.43 秒、706,806 Token。未启动第 11–20 题。

2026-12-19 · [V4 Clean 第 1–10 题独立评测](v4-formal.md)原生通过 5/10，平均 137.09 秒、617,402 Token。未达到 80%，第 11–20 题未启动。

2026-12-19 · [V4 开发验证和分段松爪诊断](clean-01-v4.md)。最新检查点双鞋通过，挂杯子失败。开发阶段记录单列。

2026-12-19 · 双臂 V2 在滚筒检查点通过后独立复测 Clean 前十题，原生通过由 3/10 提高至 4/10。第 11–20 题未启动。[两轮对照和检查点证据](clean-01-v2.md)

2026-12-19 · 双臂 V3 在 RoboTwin Clean 前十题单回合复测中原生通过 8/10，平均每题 123.06 秒、704,370 Token。第 11–20 题未启动。[V3 对照、图证与检查点](clean-01-v3.md)

Clean 第 1–10 题原生通过 3/10，失败 7 题，未判定 0 题。 [单回合评测与图证](clean-01.md)

## 第二批四个新任务 · 2026-12-18

**原生通过 3/4。** 本轮保留修订后的控制器、官方任务原句、统一工具和提示词。只修改入口，按基准目录发现任务。[运行版本](https://github.com/AlvinAi96/Roz/commit/86d87dd) · [逐题记录、用量和哈希](dual-arm/second/runs.json)

| 任务 | 种子 | 原生结果 | 动作步 | 耗时（秒） | Token | 初始观测 | 最后观测 |
|---|---:|---|---:|---:|---:|:---:|:---:|
| 积木交接 | 0 | PASS | 62 | 169.71 | 685,350 | ![积木交接初态](dual-arm/second/handover_block-start.png) | ![积木交接末帧](dual-arm/second/handover_block-end.png) |
| 异型双瓶 | 1 | FAIL | 11 | 91.93 | 285,417 | ![异型双瓶初态](dual-arm/second/pick_diverse_bottles-start.png) | ![异型双瓶末帧](dual-arm/second/pick_diverse_bottles-end.png) |
| 双罐入盒 | 0 | PASS | 57 | 133.25 | 680,554 | ![双罐入盒初态](dual-arm/second/place_cans_plasticbox-start.png) | ![双罐入盒末帧](dual-arm/second/place_cans_plasticbox-end.png) |
| 两块积木堆叠 | 0 | PASS | 58 | 141.63 | 563,649 | ![两块积木堆叠初态](dual-arm/second/stack_blocks_two-start.png) | ![两块积木堆叠末帧](dual-arm/second/stack_blocks_two-end.png) |

每题使用一个独立会话和一个有效初态，Clean、Aloha-AgileX、RGB-D、GPT-6.3 Astra medium。四个在线回合的平均耗时为 134.13 秒，按各自从环境启动到模型关闭的时间计算，不除以并发数。每题平均 553,742 Token，每题最多 32 次工具调用。首次初始化时，异型双瓶的种子 0 被模拟器判为不稳定，模型尚未启动，作为 UNKNOWN 单列，耗时 8.63 秒。随后顺序使用种子 1。没有为已执行动作的任务更换种子或重跑。

异型双瓶执行了 11 步，模型发出结束请求，未触发原生成功。末帧中夹爪在主相机视野外，无法确认两瓶是否都被稳定抓持。未用评分条件补写指令。此轮新增资产目录为 `objects/062_plasticbox` 和 `objects/071_can`。全套测试 337 项，314 通过、23 跳过。


### 交接积木的中间过程

| 左手持块 | 右手合拢 | 左手退出，右手接住 |
|:---:|:---:|:---:|
| ![左手抓取](dual-arm/second/handover-013.png) | ![右手接触](dual-arm/second/handover-018.png) | ![右手接住](dual-arm/second/handover-020.png) |

第 18 次工具调用让右爪闭合，第 19 次让左爪打开，第 20 次让左手撤离。最后由右臂移到蓝垫上方并松爪。以上图像均来自同一次在线执行。

## 双臂控制修订与单题复测

**跟踪偏差已在原失败动作上复核，双瓶在线复测仍为原生 FAIL。** 首轮四题结果保留在下方。两轮指令与控制接口有变化，未合并成绩。

### 先检查同一条动作请求

用旧日志在独立进程复现第一次移动，只比较机器人本体反馈。旧逆解的两臂第五轴目标均接近 −179°，实测约 −97° 和 −98°。旧控制器根据目标关节判断工具姿态，再从实测位置开始插值，两者不一致时会反复拒绝第一段路径。具体是哪一处物理干涉没有确认。

| 同一对目标位置 | 左臂位置误差 | 右臂位置误差 |
|---|---:|---:|
| 原控制器 | 216.08 mm | 276.67 mm |
| 新控制器，自动选择约 30° 倾角 | 3.02 mm | 3.02 mm |

这是位置跟踪对照，姿态约束已放宽。明确指定 0° 时只接受竖直解。平台限位与平行夹爪对称性放在 Aloha 运动学中。通用控制器按实测关节规划并逐步核对反馈，位置偏差超过 35 mm 或姿态偏差超过 20° 就撤销未执行的路点。[工具输入及边界](../../../src/roz_dual/README.md)

### 再让模型从新会话开始

只输入官方任务原句 `simultaneously pick up one bottle with each arm`。删除旧版手写的移动方向、把手抓法和固定操作步骤。策略只使用当次图像、可见深度和本体反馈，不读取历史目标、物体真值、专家动作、评分逻辑或奖励。原生终止由宿主处理。

| 合拢夹爪 | 两臂抬升后 |
|---|---|
| ![双臂合拢](dual-arm/feedback01-010.png) | ![双臂抬升](dual-arm/feedback01-011.png) |

同一 Clean 初态、种子 0。模型发出 6 次移动请求，全部执行，共 14 个原生动作步。两臂最大位置偏差分别为 4.17 和 3.56 mm。画面显示两瓶随夹爪抬升，模型主动结束，原生成功信号未触发。没有补写额外终点或人工改分。[复测用量、各步误差及记录哈希](dual-arm/feedback01.json)

外层命令返回 143，原因未确认。已核对模型会话为 completed，13 次调用和回复与事件日志一致，最后一次是 finish。14 步动作及反馈齐全，结果文件已写入。此记录保留进程异常标记。

### 可复查的验证

在下方环境配置完成后，从 RoboTwin 根目录执行 `python "$ROZ_ROOT/scripts/check_dual_ik.py"`。仅用机器人 URDF 和 48 个合成目标进行逆解与正解核对。严格竖直覆盖 24/48，自动倾角覆盖 48/48。这项检查不包含物理碰撞、抓持或任务评分。全套单元测试 336 项，313 通过、23 跳过。单臂目录未改动。

## 首轮结果 · 2026-12-18

**原生通过 3/4（75%）**，其中需要两臂协作的任务通过 2/3。每题只试一个初态，均为新会话。首题成功后并行启动其余三题，四题结束即停止，未补跑。

| 任务 | 原生判定 | 动作步 | 耗时（秒） | Token | 初始观测 | 最后观测 |
|---|---|---:|---:|---:|:---:|:---:|
| 双臂抬滚筒 | PASS | 12 | 71.86 | 229,124 | ![双臂抬滚筒初态](dual-arm/grab_roller-start.png) | ![双臂抬滚筒末帧](dual-arm/grab_roller-end.png) |
| 双臂抬锅 | PASS | 13 | 79.61 | 206,679 | ![双臂抬锅初态](dual-arm/lift_pot-start.png) | ![双臂抬锅末帧](dual-arm/lift_pot-end.png) |
| 双手各抓一瓶 | FAIL | 1 | 141.65 | 549,747 | ![双手各抓一瓶初态](dual-arm/pick_dual_bottles-start.png) | ![双手各抓一瓶末帧](dual-arm/pick_dual_bottles-end.png) |
| 单侧按铃 | PASS | 5 | 66.54 | 182,545 | ![单侧按铃初态](dual-arm/click_bell-start.png) | ![单侧按铃末帧](dual-arm/click_bell-end.png) |

平均每题 **89.92 秒**、**292,024 Token**。耗时从启动任务环境到关闭模型客户端，包含在线决策，按各自耗时计算。动作步为进入原生动作循环的次数。双瓶任务 18 次移动请求中有 17 次在执行前被拒绝，仅执行 1 步。详见[双瓶任务的控制偏差](#双瓶任务的控制偏差)与[逐题记录和日志哈希](dual-arm/runs.json)。

## 与原方案的差异

| 范围 | 原方案 | 本轮实现范围 |
|---|---|---|
| 开发顺序 | 先做 Robosuite 的三个双臂任务 | 直接用 RoboTwin 的 Aloha-AgileX 做开发验证，避免维护两套新控制器 |
| 运行入口 | 一次性抽象通用机器人接口 | 单独的双臂入口和 Python 3.10 环境，单臂 CLI 无需加载 SAPIEN |
| Agent | 共用规划和分段 Python 执行 | 复用 Roz 的 ProductClient 和临时会话。双臂只开放图像、深度测量和同步路点，单臂的提示词和工具保持原样 |
| 运动 | 通用双臂规划、避碰、交接 | 先验证两臂独立目标、同一仿真时钟和夹爪控制。完整避碰与通用交接留待验证 |
| 记录 | 统一回放、恢复和成本统计 | 双臂独立输出目录。不同物理引擎之间不共用快照，也不覆盖单臂成绩 |

## 首轮试跑边界

使用 `demo_clean`、固定种子 0、RGB-D 和机器人自身反馈。先跑 `grab_roller`，原生通过后才增加 `lift_pot`、`pick_dual_bottles`、`click_bell`。前三题考察双臂操作，最后一题考察选择一只手操作时另一只手保持。四题后停止。保留未通过和中断记录。

由模型看图下发动作，禁止读取场景物体真值、专家轨迹或判定条件。以 RoboTwin 的原生动作循环与成功信号计分。固定种子未经过专家筛选，使用深度、在线推理与自定义任务简述，属于工程试跑，不能与[官方榜单](https://robotwin-platform.github.io/leaderboard)直接比较。

## 运行开发分支入口

在独立 Linux 工作目录准备 NVIDIA Vulkan、Git、uv、已登录且可使用 GPT-6.3 Astra 的 Codex CLI。以下命令从 Roz 开发分支根目录执行。单臂的虚拟环境不参与安装。

```bash
export ROZ_ROOT="$PWD"
WORK=$(mktemp -d "$HOME/roz-robotwin.XXXXXX")
cd "$WORK"
uv venv --python 3.10 venv
source venv/bin/activate
uv pip install 'torch==2.4.1+cpu' --index-url https://download.pytorch.org/whl/cpu
uv pip install -r "$ROZ_ROOT/src/roz_dual/requirements.txt"
git clone https://github.com/RoboTwin-Platform/RoboTwin.git
cd RoboTwin
git checkout --detach 11702113eb0ef07d57222e2de88770d020b925c5
git apply "$ROZ_ROOT/docs/robotwin-qpos.patch"
export PYTHONPATH="$ROZ_ROOT/src:$PWD"
```

从[官方资产库](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main)下载 `embodiments.zip` 和 `objects.zip`，在 `assets/` 内解压。Clean 试跑用到 `embodiments/aloha-agilex`、`objects/{102_roller,060_kitchenpot,001_bottle,050_bell}` 和 `objects/{objaverse/list.json,same.json}`。本机按 ZIP 索引提取所需物体并校验各条目 CRC，未下载随机背景。

```bash
# 每次使用新的输出目录。此命令会调用在线模型。
python -m roz_dual grab_roller "$WORK/roller01" --seed 0
cat "$WORK/roller01/result.json"
```

[双臂包](../../../src/roz_dual/README.md)与 `src/roz` 平级。原有单臂评测会对后者递归计算指纹，分开存放可避免新模块进入原有清单。双臂使用独立进程，模型只看到头部相机、可见表面测距和夹爪中心坐标。每次动作先解双臂目标，再把左右各六个关节及夹爪组成一条 14 维命令。图像和动作按调用顺序保存在输出目录。

[兼容补丁](../../robotwin-qpos.patch)只延迟导入 CuRobo。初始化时用 MPLib 处理夹爪插值和关节时间参数化，在线动作调用原生 `take_action(qpos)`。不使用 CuRobo 专家、点云采样或预录动作。上游可能打印 CuRobo 与 PyTorch3D 未安装的提示。因本机 OIDN 报错，保留 RT 渲染并关闭降噪。原生循环首次触发成功时停止，不保证后续持续稳定。推理未正常结束或未执行动作均记为 UNKNOWN。

## 首轮验证范围

- 运行版本为 [f231b5c](https://github.com/AlvinAi96/Roz/commit/f231b5c8fc1659f1c1f8faf43616f48895da5108)，Codex CLI 0.175.0，GPT-6.3 Astra medium。独立虚拟环境通过 `uv pip check`。
- 在开发分支用原有 Python 解释器和 `PYTHONPATH=src` 执行 `python -m unittest discover -s tests -v`。首轮开发中两项冻结检查报告运行文件变化。移出单臂源码树后，完整重跑 332 项，309 项通过，23 项按依赖或显式开关跳过。
- 与主分支对比，`roz.records.provenance.provenance()` 的 140 项运行文件和操作技能哈希全部相同。没有重新执行 LIBERO-PRO 在线评测，不据此推断模型耗时或成功率保持不变。

## 双瓶任务的控制偏差

第 6 次工具调用送出了第一条 14 维关节命令。按 URDF 正运动学计算，命令对应的两臂位置与目标一致。动作返回的实际夹爪位置却偏离目标。

| 机械臂 | 目标位置（米） | 动作后反馈（米） | 位置误差 |
|---|---|---|---:|
| 左臂 | (−0.200, 0.045, 1.035) | (−0.3614, 0.1119, 1.1621) | 21.6 cm |
| 右臂 | (0.100, 0.010, 1.035) | (−0.0208, −0.0948, 1.2608) | 27.7 cm |

第 7 次调用再次请求相同终点。离线代入[路点生成逻辑](../../../src/roz_dual/control.py)，两个终点均可解，但两侧的第一个插值点均未通过当前逆解器。首轮代码按关节目标判断夹爪已竖直，却从实际位置开始插值。发生跟踪偏差后，两者可能不一致。首条动作偏离的物理原因仍待检查。上方修订记录给出了位置跟踪对照。
