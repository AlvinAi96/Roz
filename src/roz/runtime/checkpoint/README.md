# 检查点与分段调试

## 模块职责

把仿真现场留在宿主。开发者可以在新目录恢复一次操作开始前的状态，运行原操作或替换请求。调试不调用模型，不回写原成绩，不返还之前用掉的预算。

## 能力介绍

| 脚本 | 负责做什么 |
|---|---|
| [session.py](session.py) | 在本地会话保存和恢复分支。正式会话禁止回退。 |
| [record.py](record.py) | 动作下发前记录编号和余量，封存后生成清单。 |
| [archive.py](archive.py) | 保存数值数组和物理数据，共用相同内容，读取时核对摘要。 |
| [branch.py](branch.py) | 列出检查点，在独立目录按原权限运行一次请求。 |

## 各基准保存什么

| 基准 | 编号 | 恢复内容 |
|---|---|---|
| [LIBERO-PRO](../segments/README.md) | 失败程序段 | MuJoCo、控制器和传感器随机状态 |
| [RoboTwin](../../benchmarks/robotwin/checkpoint.py) | 动作 | PhysX、夹爪目标、图像和当时的物体引用 |
| [RoboDojo](../../benchmarks/robodojo/checkpoint.py) | 动作 | Isaac Lab 双臂、刚体、关节物体和控制器 |
| [BEHAVIOR](../../benchmarks/behavior/checkpoint.py) | 动作 | OmniGibson、关节目标和指令里程 |

双臂任务中的短程序可以有多个动作。每个动作单独编号，测量和预检不存物理快照，编号可能不连续。

## 从一处失败开始

使用该基准的仿真环境。把 `RUN` 设为原回合目录，`DEBUG` 设为原目录之外的新路径。先查看实际编号。

```bash
# 列出原回合的检查点编号及每个检查点可用的恢复方式。
roz checkpoints --source "$RUN"

# 恢复编号 4 的现场，在新目录中重新执行原请求。
roz replay-segment --source "$RUN" --segment 4 --run "$DEBUG"
```

- `checkpoint` 直接恢复。加 `--request fix.json` 试改动。LIBERO-PRO 提供完整的程序段 JSON，其余三套提供一个获准操作或受限程序请求。
- `confirmed_actions` 需要显式加 `--from-actions`，例如当前 Isaac Sim 的布料场景。系统重放已确认的前置动作，逐步核对本体反馈。布料的形状还需查看恢复画面。
- `unavailable` 表示存档未完成。不能把复用旧回执当作仿真执行。

例如在 RoboDojo 把原动作换成原地等待两步，核对夹持是否稳定。

```bash
# 将原地等待两步的替换请求写入 fix.json。
printf '%s\n' '{"hold":2}' > fix.json

# 从同一检查点运行替换请求，将结果另存到 ${DEBUG}-hold 目录。
roz replay-segment --source "$RUN" --segment 4 --run "$DEBUG-hold" --request fix.json
```

在新目录的 `replay.json` 里核对起点 `source_env_step`、实际步数 `executed` 和余量 `steps_remaining`。其中 `success` 只表示请求执行状态。LIBERO-PRO 的来源与预算在 `private/replay-source.json`，程序结果见 `events.jsonl`。

## 使用条件

- LIBERO-PRO 沿用原渲染器和显卡编号。程序若要规划或分割，用 `--pyroki-socket`、`--sam3-socket` 指定已启动的服务。
- RoboTwin 在原生工程目录运行。查询实例时沿用 `ROZ_DUAL_SAM3`。第 0 步的物理状态如果逐字节相同，跳过重复写入，避免重置接触缓存。其他情况写入后核验，所有恢复都核对关节。
- RoboDojo 需要[准备好的工作目录](../../../../scripts/robodojo/README.md)，BEHAVIOR 需要同版数据。直接恢复时先复用原动作看到的传感器帧，另存 `rendered-*.png` 供比对。动作执行后读取新观测。
- 旧版双臂回合没有快照索引。原目录内的图像、日志与 `private/` 需要一起保留。

仅使用自己生成、可信且版本兼容的存档。快照包含私有仿真数据，不应传给模型或放进公开复现包。物理接触和渲染可能存在浮点差异。调试通过后，用干净版本从原初态重新评测。

[信息边界](../../../../docs/development/information-access.md) · [运行时](../README.md) · [测试](../../../../tests/runtime/README.md)
