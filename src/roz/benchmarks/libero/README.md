# LIBERO-PRO · Panda 单臂

## 模块职责

这里决定本次单臂任务有哪些工具、参数怎么写、哪些操作需要交给程序执行。加载场景和控制机器人由 [LIBERO-PRO 环境](../../envs/libero_pro.py) 负责。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`adapter.py`](adapter.py) | 根据会话权限声明 `robot` 接口，组合当前可用的工具、参数说明与单臂操作指引。 |

## 跟一次闭爪

模型先取得相机画面，查询可以直接请求或批量提交。闭合夹爪会移动机器人，需要通过 `execute` 提交。直接发 `tool` 请求调用 `gripper` 会被拒绝。

- [RobotBroker](../../agent/codex.py) 检查本次会话允许的命令。
- [程序接口](../../runtime/worker.py) 把 `gripper("close")` 交给[工具分派](../../runtime/robot_api.py)。
- [夹爪工具](../../tools/action/single/gripper.py) 返回实测开度和步数。是否抓稳另看[抓取检查](../../tools/verification/common/grasp_check.py)。

外层 `execute` 提交整段程序。程序里的 `execute(plan_id)` 则执行已经规划好的轨迹。

[配置](../../../../configs/libero/tools.json) · [操作指引](../../skills/libero/SKILL.md) · [程序内检查](checks/README.md) · [运行](../../../../scripts/libero/README.md) · [基准索引](../README.md)
