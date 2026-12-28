# 本地查看任务回放

## 模块职责

把 Roz 的单次运行目录或批次计划打开成网页。可以从某次模型请求跳到对应的操作记录，对照画面、耗时和最终结果。这里读取 `roz view` 支持的记录格式，其他仿真器的原始目录要按[各自说明](../../../scripts/README.md)回放。

## 启动页面

| 脚本名称 | 负责做什么 |
|---|---|
| [`server.py`](server.py) | 在本机提供只读页面和允许下载的文件，限制可见范围。 |
| [`batch.py`](batch.py) | 从批次计划找到各题的结果，检查文件是否完整。 |
| [`pages.py`](pages.py) | 将网页地址映射到模板、样式和脚本，读取对应文件。 |

## 修改页面内容

| 脚本名称 | 负责做什么 |
|---|---|
| [`templates/viewer.js`](templates/viewer.js) | 加载运行记录，管理筛选、选中状态与页面刷新。 |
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

两条命令任选一条。任务进行时，私有评分和检查点不会出现在页面上。没有录像时仍可查操作记录。

[回放说明](../../../docs/guides/replay.md) · [页面测试](../../../tests/web/README.md) · [运行记录](../records/README.md)
