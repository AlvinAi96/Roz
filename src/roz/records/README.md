# 运行记录

从 `run.sqlite` 按分支、事件、程序和调用编号追踪一次操作。文本导出见 `events.jsonl`。批次从 `plan.json` 定位到 `cases/<id>/run/`。

| 要查什么 | 相对路径 |
|---|---|
| 片段源码、请求、输出和错误 | `artifacts/segments/<编号>/` |
| 原图、标定、获准的深度与量测 | `artifacts/sensing/<观测编号>/` |
| 预览图、规划结果 | `artifacts/frames/`、`artifacts/planning/` |
| 模型可见输入输出和用量 | `artifacts/model_calls/` |
| 仅供宿主的恢复状态及评分依据 | `checkpoints/`、`private/` |

## 修改记录

- 在 [store.py](store.py) 和 [database.py](database.py) 定义存储和查询。[execution.py](execution.py) 还原执行顺序，[terminal.py](terminal.py) 读取宿主终局，[provenance.py](provenance.py) 核对运行版本。
- 一个动作分别记录请求、下发和反馈。跨帧检查保留所有观测编号。中断后没有收到反馈的部分记未知。
- [accounting.py](accounting.py) 按 `call_id` 去重。外部模型记录 `provider`、`model`、可见请求、响应、错误、`usage`、`cost_usd` 和 `elapsed_s`。缺失项留空，不写密钥或隐藏推理。
- 新字段同步[报告](../eval/README.md)、[页面](../web/README.md)和[测试](../../../tests/README.md)。发布前核对可见范围，原始工作目录只供本地使用。
