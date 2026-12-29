# 本地查看任务回放

## 模块职责

用 `roz view` 查看四套基准的请求、操作、相机画面与终局。只读运行目录，无需连接模型或仿真器。

## 启动页面

| 脚本名称 | 负责做什么 |
|---|---|
| [`server.py`](server.py) | 在本机提供只读页面和允许下载的文件，限制可见范围。 |
| [`batch.py`](batch.py) | 从批次计划找到各题的结果，检查文件是否完整。 |
| [`requests.py`](requests.py) | 按请求号和操作号配对回执，校验每张图的文件名与内容摘要。 |
| [`outcomes.py`](outcomes.py) | 从双臂和移动双臂的原生结果中读取已完成回合的任务和判定。 |
| [`pages.py`](pages.py) | 将网页地址映射到模板、样式和脚本，读取对应文件。 |

## 修改页面内容

| 脚本名称 | 负责做什么 |
|---|---|
| [`templates/viewer.js`](templates/viewer.js) | 加载运行记录，管理筛选、选中状态与页面刷新。 |
| [`templates/requests.js`](templates/requests.js) | 逐项展示一次请求中的操作、代码、工具回执和多机位画面。 |
| [`templates/timeline.js`](templates/timeline.js) | 把执行记录整理为可定位的时间线。 |
| [`templates/timeline-view.js`](templates/timeline-view.js) | 显示时间线，处理展开步骤和切换片段。 |
| [`templates/playback.js`](templates/playback.js) | 把当前操作和视频播放位置对应起来。 |
| [`templates/evidence.js`](templates/evidence.js) | 整理并展示观测、程序和调用依据。 |
| [`templates/tool-table.js`](templates/tool-table.js) | 按工具展示调用数据。 |

页面结构在 [index.html](templates/index.html)，布局和样式在 [viewer.css](templates/viewer.css)。

## 查看一个回合或一批任务

```bash
# 启动单个回合的回放页，查看观测、操作时间线和任务结果。
roz view --run "$RUN"

# 按批次计划启动回放页，浏览各题结果并切换到单题记录。
roz view --plan "$OUT/plan.json"
```

`--run` 指向[单个回合](../../../docs/guides/replay.md#查看单个回合)，`--plan` 用于 Roz 批次。运行中的本地会话不显示私有评分和检查点。双臂与移动双臂回合需先完成运行并生成对应判定文件。

[回放说明](../../../docs/guides/replay.md) · [页面测试](../../../tests/web/README.md) · [运行记录](../records/README.md)
