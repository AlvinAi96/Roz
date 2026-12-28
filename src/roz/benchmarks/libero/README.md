# LIBERO-PRO · Panda 单臂

## 模块职责

加载指定任务和初态，把查询和动作交给 Panda 单臂环境。四套基准共用 [Interface](../../runtime/policy/interface.py)。这里通过 `SessionTools` 登记本地会话，允许先估计动作步数，再提交整段程序。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`spec.py`](spec.py) | 检查 RGB-D 权限、动作上限、保留步数和失败快照开关。 |
| [`tasks.py`](tasks.py) | 查找上游任务、初态文件与控制器，核对评测场景。 |
| [`backend.py`](backend.py) | 创建 MuJoCo 环境，采集图像、执行动作，向宿主提供原生判分。 |
| [`adapter.py`](adapter.py) | 登记可用操作、允许合并的查询和本地会话权限。 |
| [`prompts.py`](prompts.py) | 给模型说明命令格式、工具参数和调用示例。 |
| [`policy.py`](policy.py) | 接收命令，校验工具权限和图片来源，保存用量与结束状态。 |
| [`queries.py`](queries.py) | 整理测量结果和规划路径，按输入顺序匹配候选图片。 |

## 跟一次闭爪

模型先看图，按需要查询位置，再用 `execute` 提交程序。[程序段执行器](../../runtime/segments/README.md) 检查估步和临时授权，调用[夹爪工具](../../tools/action/single/gripper.py)。闭爪后查看新图和开度，再做[抓取检查](../../tools/verification/common/grasp_check.py)。

外层 `execute` 提交整段程序。程序里的 `execute(plan_id)` 执行已经规划好的轨迹。

[参数](../../../../configs/libero/run.json) · [操作指引](../../skills/libero/SKILL.md) · [检查](checks/README.md) · [运行](../../../../scripts/libero/README.md) · [基准索引](../README.md)
