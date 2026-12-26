# 单次调用和多步程序

## 模块职责

同一个任务中，模型可以先查一次位置，再写一小段程序移动双臂。这里把三套双臂基准的请求交给各自的控制器。LIBERO-PRO 通过 [RobotBroker](../../agent/codex.py) 实现对应的单臂流程。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | `Policy` 检查请求类型、首次观察和剩余次数，按调用顺序保存记录。 |
| [`images.py`](images.py) | 把获准的相机画面无损编码为 PNG。发送与存档共用同一份像素。 |
| [`program.py`](program.py) | 在独立进程运行受限程序。逐次检查 `call` 请求，段间不保留变量。 |
| [`replay.py`](replay.py) | 只用已保存的公开回复重走程序分支，无需连接模型或仿真器。 |

## 一次请求算几步

一段程序先移到目标上方，再闭合夹爪。这是一次程序请求、两次控制器操作。仿真器实际走多少步，取决于路径长度和夹爪动作。

- `requests` 统计模型请求，包括计划和被拒绝的请求。
- `used` 统计提交给控制器的操作。`policy_budget` 可提示还剩多少次请求或操作。
- 控制步另计。动作被拒时，程序不能继续下发后面的动作。

第一张图必须成功取得。失败回复即使带图，也不允许继续动作。展示时仅对 `display_fields` 登记的本体读数保留六位小数，原始记录和动作参数保持原精度。

## 离线检查程序

在 `policy-events.jsonl` 中找 `execute` 对应的 `request` 编号。以下以第 3 号请求为例，`RUN` 指向这次运行目录。

```bash
python -m roz.runtime.policy.replay "$RUN" 3
```

加 `--code proposed.py` 可以检查改过的分支。回放无法告诉你一个新动作在仿真中会产生什么结果。

[运行时](../README.md) · [策略规范](../../../../docs/development/policy-standard.md) · [测试](../../../../tests/agent/test_hybrid.py)
