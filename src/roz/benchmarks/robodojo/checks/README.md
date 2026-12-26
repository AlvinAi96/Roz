# RoboDojo · 确认本次运行的场景

## 模块职责

这套评测每题只跑指定布局一次。开始前先核对题号对应的场景、种子和次数，防止重复运行或意外换题。

## 能力介绍

| 脚本名称 | 负责做什么 |
|---|---|
| [`scene.py`](scene.py) | 检查是否只启动一个环境、执行一次，并核对种子和场景文件名。 |

## 启动失败时看哪里

[启动程序](../../../../../scripts/robodojo/guard.py) 在运行端核对种子 0 和 `<任务名>_0.json`，成功后保存 `layout.json`。这些信息不会发给模型。

遇到 `SCENE_MISMATCH`，查看 `scene-rejected.jsonl` 中的 `expected` 和 `actual`。检查种子、文件名和是否重复使用了旧目录。保留已有结果。

等待指令 `hold` 的步数由[通用检查](../../../checks/common/README.md)处理。

[基准入口](../README.md) · [检查测试](../../../../../tests/benchmarks/test_checks.py) · [检查总览](../../../checks/README.md)
