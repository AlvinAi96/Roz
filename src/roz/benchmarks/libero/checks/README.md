# LIBERO-PRO · 为什么有的检查被跳过

## 模块职责

Roz 根据宿主的 `visual_execution` 标志决定是否跳过独立诊断。固定程序段和在线短程序设置这个标志的时机不同。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`coverage.py`](coverage.py) | 判断当前是否在视觉控制程序内部，以及所请求的诊断能否在这里执行。 |

## 什么时候能检查

`check`、`check_grasp`、`check_place` 和 `check_collision` 受这条规则限制。

- [固定程序段](../../../runtime/segments/runner.py)设置 `visual_execution=true` 时，段内诊断返回 `status=NOT_CHECKED` 和 `incident.action=SKIP_DIAGNOSTIC`。程序可继续，跳过检查不代表动作成功。
- 在线 `robot` 短程序按[单项操作](../control.py)设置标志。动作结束后标志复位，同一段内后续的 `call` 仍可请求已授权的诊断。
- 如果执行模式缺失或格式不对，拒绝这次请求。
