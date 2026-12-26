# 抓放时的观测与动作记录

## 模块职责

同一个杯子在抓取前后会出现在不同的画面里。这里负责找到对应的观测、核对来源，并记录抓放过程中实际完成了哪些步骤。

| 脚本名称 | 负责做什么 |
|---|---|
| [evidence.py](evidence.py) | 按候选编号找回原图、测量和夹爪位置，检查记录是否属于当前执行过程，保存检查结果。 |
| [manipulation_evidence.py](manipulation_evidence.py) | 为抓放流程记录剩余步数、每段动作和观察结果。换视角后帮助匹配物体与目的地。 |

## 怎么用

[抓取检查](../../tools/verification/common/grasp_check.py) 用 `sample` 找回试提前后的候选，再用 `record` 保存判断依据。[放置工具](../../tools/action/single/closed_place.py) 则通过 `Manipulation` 记录当前阶段和停止原因。

从检查点恢复后，先确认记录属于当前执行分支。找不到对应观测时需要重新测量。

[函数索引](../README.md) · [回合记录](../../records/README.md)
