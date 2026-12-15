# 运行证据与费用

每个任务进程只写自己的运行目录。按事件查明哪段程序发出了动作、当时看到什么、环境走了几步和模型消耗了多少。网页、报表和经验提取共用读取接口。

## 从哪里读

[Runtime.event](../runtime/session.py) 关联分支、脚本、调用编号和仿真步数，然后交给 [store.py](store.py)。[database.py](database.py) 在同一个 SQLite 事务中写事件和索引，再导出 JSONL。运行中断时，缺少结果的调用保留 RESULT_UNKNOWN。读取旧版目录时仍支持只有 JSONL 的记录。

- [accounting.py](accounting.py) 按模型回执编号去重，分别统计已知费用、未知条数与用量。
- [provenance.py](provenance.py) 记录代码、页面和通用 Skill 摘要。
- [terminal.py](terminal.py) 给查看器返回宿主结束后的终局摘要。

## 运行目录

| 相对路径 | 怎么看 |
|---|---|
| `run.sqlite` | 只读查询 run、branches、segments、events、calls、observations、checkpoints |
| `artifacts/segments/001/` | 第一段的 program.py、请求、标准输出、错误和结果 |
| `artifacts/sensing/<obs_id>/` | RGB、标定、获准的深度以及该帧产生的测量 |
| `artifacts/frames/`、`artifacts/planning/` | 环境预览与规划结果 |
| `artifacts/model_calls/` | 模型可见输入输出和报告的用量 |
| `events.jsonl` | 可用文本编辑器查看的逐行事件导出 |
| `checkpoints/`、`private/` | 私有仿真状态、来源和原生评分，禁止交给默认策略 |

## 调用与排查

网页和报表调用 `read_events(root / "events.jsonl")`，获取数据库中的事件及导出是否残缺。完整导出行与数据库冲突时直接报错。报表通过 `load_run_report(root)` 汇总账单。模型费用缺失时总额保持未知。

回放使用 `/api/execution` 读取 [execution_trace](execution.py)。响应包含 `schema`、`plans` 和 `submissions`。每次程序由 `segment_submitted` 事件编号关联独立的前置检查、准入拒绝或执行起止、后置检查。条件组区分 `undeclared`、`unavailable` 和 `recorded`，实测值与阈值从检查证据读取。旧记录按同一调用、分支和阶段关联检查，缺少关联时保留缺失。`title` 来自计划提交。旧阶段可显示 `goal`。

运行[首页示例](../../../README.md)后，在仓库根目录执行以下命令追查动作。

```bash
python - <<'PY'
import sqlite3

db = sqlite3.connect("file:runs/first-session/run.sqlite?mode=ro", uri=True)
for row in db.execute("""
    SELECT e.id, e.branch, e.env_step, c.tool, c.status, s.directory
    FROM events e
    JOIN calls c ON e.call_id = c.call_id
    LEFT JOIN segments s ON s.number = e.segment_no
    WHERE e.kind = 'action'
    ORDER BY e.id
"""):
    print(row)
db.close()
PY
```

预期有一条 step 动作，仿真步数为 1，程序目录为 `artifacts/segments/001`。
需要追溯恢复来源时，branches.parent 是存档所在分支，restored_from 是恢复前实际所在分支。两者可能不同。

## 验证

```bash
python -m unittest discover -s tests -p test_database.py -v
python -m unittest discover -s tests -p test_accounting.py -v
```

预期篡改导出会被拒绝，重复回执不会重复扣费，中断和缺失费用不冒充成功或零成本。

SQLite 第 2 版新增 `check_observations`。一次检查可引用多帧，同一帧也可同时测量容器和目标。用 event_id 找检查，按 role 区分前后帧、已抬升的中间帧和容器，按 obs_id 查 observations，按 candidate_id 找测量目录。旧版数据库保留原始事件，不要求原地升级。
