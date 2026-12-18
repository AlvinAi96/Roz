# Roz 双臂开发记录

从单臂基线 [a5b6f3b](https://github.com/AlvinAi96/Roz/commit/a5b6f3b) 建立独立工作树和 `feature/dual-arm` 分支。当前目标是在 [RoboTwin 2.0](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5) 上验证在线控制，保留 LIBERO-PRO 的代码、依赖、历史记录与评分口径。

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

## 试跑边界

使用 `demo_clean`、固定种子 0、RGB-D 和机器人自身反馈。先跑 `grab_roller`，原生通过后才增加 `lift_pot`、`pick_dual_bottles`、`click_bell`。前三题考察双臂操作，最后一题考察选择一只手操作时另一只手保持。四题后停止。保留未通过和中断记录。

由模型看图下发动作，禁止读取场景物体真值、专家轨迹或判定条件。以 RoboTwin 的原生动作循环与成功信号计分。固定种子未经过专家筛选，使用深度、在线推理与自定义任务简述，属于工程试跑，不能与[官方榜单](https://robotwin-platform.github.io/leaderboard)直接比较。

## 复现本轮入口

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

[双臂包](../src/roz_dual/README.md)与 `src/roz` 平级。原有单臂评测会对后者递归计算指纹，分开存放可避免新模块进入原有清单。双臂使用独立进程，模型只看到头部相机、可见表面测距和夹爪中心坐标。每次动作先解双臂目标，再把左右各六个关节及夹爪组成一条 14 维命令。图像和动作按调用顺序保存在输出目录。

[兼容补丁](robotwin-qpos.patch)只延迟导入 CuRobo。初始化时用 MPLib 处理夹爪插值和关节时间参数化，在线动作调用原生 `take_action(qpos)`。不使用 CuRobo 专家、点云采样或预录动作。上游可能打印 CuRobo 与 PyTorch3D 未安装的提示。因本机 OIDN 报错，保留 RT 渲染并关闭降噪。原生循环首次触发成功时停止，不保证后续持续稳定。推理未正常结束或未执行动作均记为 UNKNOWN。

## 验证范围

- 运行版本为 [f231b5c](https://github.com/AlvinAi96/Roz/commit/f231b5c8fc1659f1c1f8faf43616f48895da5108)，Codex CLI 0.175.0，GPT-6.3 Astra medium。独立虚拟环境通过 `uv pip check`。
- 在开发分支用原有 Python 解释器和 `PYTHONPATH=src` 执行 `python -m unittest discover -s tests -v`。首轮开发中两项冻结检查报告运行文件变化。移出单臂源码树后，完整重跑 332 项，309 项通过，23 项按依赖或显式开关跳过。
- 与主分支对比，`roz.records.provenance.provenance()` 的 140 项运行文件和操作技能哈希全部相同。没有重新执行 LIBERO-PRO 在线评测，不据此推断模型耗时或成功率保持不变。

## 双瓶任务的控制偏差

第 6 次工具调用送出了第一条 14 维关节命令。按 URDF 正运动学计算，命令对应的两臂位置与目标一致。动作返回的实际夹爪位置却偏离目标。

| 机械臂 | 目标位置（米） | 动作后反馈（米） | 位置误差 |
|---|---|---|---:|
| 左臂 | (−0.200, 0.045, 1.035) | (−0.3614, 0.1119, 1.1621) | 21.6 cm |
| 右臂 | (0.100, 0.010, 1.035) | (−0.0208, −0.0948, 1.2608) | 27.7 cm |

第 7 次调用再次请求相同终点。离线代入[路点生成逻辑](../src/roz_dual/control.py)，两个终点均可解，但两侧的第一个插值点均未通过当前逆解器。当前代码按关节目标判断夹爪已竖直，却从实际位置开始插值。发生跟踪偏差后，两者可能不一致。首条动作偏离的物理原因仍待检查。后续建议先记录实际关节反馈并验证安全撤回，再评估是否增加任务。
