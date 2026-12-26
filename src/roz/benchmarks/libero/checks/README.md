# LIBERO-PRO · 为什么有的检查被跳过

## 模块职责

抓取程序执行到一半时，物体可能还在移动。此时若程序要求独立检查抓取结果，Roz 会跳过这次检查并标记 `NOT_CHECKED`。程序仍可继续。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`coverage.py`](coverage.py) | 判断当前是否在视觉控制程序内部，以及所请求的诊断能否在这里执行。 |

## 什么时候能检查

`check`、`check_grasp`、`check_place` 和 `check_collision` 受这条规则限制。

- 在视觉控制程序里调用时，返回 `SKIP_DIAGNOSTIC`。它不能证明动作成功。
- 程序结束后，模型可根据最新画面单独调用已授权的检查。
- 如果执行模式缺失或格式不对，拒绝这次请求。

[实际调用处](../../../runtime/segments/robot_api.py) · [检查总览](../../../checks/README.md) · [单臂入口](../README.md)
