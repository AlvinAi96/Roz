# LIBERO-PRO · Panda 单臂

## 模块职责

加载指定任务和初态，把模型提出的查询与动作交给单臂环境。其他基准和这里共用[模型请求入口](../../runtime/policy/README.md)。本目录维护 LIBERO-PRO 的参数、控制和计分规则。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`spec.py`](spec.py) | 检查 RGB-D 权限、动作上限、保留步数和失败快照开关。 |
| [`tasks.py`](tasks.py) | 查找上游任务、初态文件与控制器，核对评测场景。 |
| [`backend.py`](backend.py) | 创建 MuJoCo 环境，采集图像、执行动作，向宿主提供原生判分。 |
| [`adapter.py`](adapter.py) | 声明允许的操作。只读请求可以直接执行，动作需交给带估步的程序段。 |
| [`policy.py`](policy.py) | 连接本地会话，把公开观察和模型回执交给共同的 Policy，保存用量和结束状态。 |
| [`queries.py`](queries.py) | 整理测量结果和规划路径，按输入顺序匹配候选图片。 |

## 跟一次闭爪

模型先看图，按需要查询位置，再用 `execute` 提交程序。[程序段执行器](../../runtime/segments/README.md) 检查估步和临时授权，调用[夹爪工具](../../tools/action/single/gripper.py)。闭爪后查看新图和开度，再做[抓取检查](../../tools/verification/common/grasp_check.py)。

外层 `execute` 提交整段程序。程序里的 `execute(plan_id)` 执行已经规划好的轨迹。

[参数](../../../../configs/libero/run.json) · [操作指引](../../skills/libero/SKILL.md) · [检查](checks/README.md) · [运行](../../../../scripts/libero/README.md) · [基准索引](../README.md)
