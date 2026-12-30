# 本地查看任务回放

## 模块职责

`roz view` 只读现有记录，无需连接模型或仿真器。总览按基准列出任务，详情页将录像位置与计划、实际请求和工具回执关联。运行中的本地会话沿用原有的可见信息限制。

## 读取记录

| 脚本名称 | 负责做什么 |
|---|---|
| [`server.py`](server.py) | 在本机提供只读路由，按字节范围发送录像，限制可下载的文件。 |
| [`catalog.py`](catalog.py) | 合并多个批次与原生回合，核对录像、封面和清单路径。 |
| [`batch.py`](batch.py) | 从 Roz 批次计划找到各题的封存结果，核对录像的时间信息。 |
| [`requests.py`](requests.py) | 按请求号、操作号配对回执，校验本次操作引用的图片。 |
| [`outcomes.py`](outcomes.py) | 只从已完成的原生回合提取任务和判定字段。 |
| [`activity.py`](activity.py) | 匹配模型请求时间和公开反馈，核对逐次用量并估算费用。 |
| [`overview.py`](overview.py) | 从[分报告](../../../docs/benchmarks/README.md)读取基准介绍和评测方法。 |
| [`pages.py`](pages.py) | 按固定资源表加载网页模板、脚本、样式、字体和横幅。 |

## 展示与交互

| 脚本名称 | 负责做什么 |
|---|---|
| [`common.js`](templates/common.js) | 共用的图标、文本节点和单位格式。 |
| [`overview.js`](templates/overview.js) | 生成用例卡片，处理基准切换、筛选、搜索和返回位置。 |
| [`viewer.js`](templates/viewer.js) | 加载当前回合，展示运行摘要，更新导航和相邻用例。 |
| [`requests.js`](templates/requests.js) | 整理计划版本、操作与对应控制步，保留不产生动作的请求。 |
| [`timeline.js`](templates/timeline.js) | 还原本地会话阶段，计算工具调用统计。 |
| [`playback.js`](templates/playback.js) | 还原存档路径，按录像采样方式计算各操作的时间区间。 |
| [`timeline-view.js`](templates/timeline-view.js) | 同步播放器、计划、程序和多机位画面。 |
| [`tool-table.js`](templates/tool-table.js) | 将工具调用次数和耗时画成可排序、缩放的条形图。 |
| [`usage.js`](templates/usage.js) | 分开统计请求、操作与动作步，按时序关联用量，共用的 Token 不摊派。 |
| [`journal.js`](templates/journal.js) | 在 Agent 调用行对照输入、输出和执行反馈，支持从日志跳回录像。 |

[总览模板](templates/overview.html)和[详情模板](templates/index.html)共用[基础样式](templates/viewer.css)，各自的布局在[总览样式](templates/overview.css)与[详情样式](templates/detail.css)。

字体随安装包提供，浏览器只从本地服务加载。英文和数字用 Geist，代码用 Fira Code，中文用 Noto Sans SC。中文字体只保留仓库源码和文档中的汉字及常用标点，其他字由系统字体补齐。来源和许可见 [OFL.txt](templates/fonts/OFL.txt)。

## 启动回放

```bash
# 查看单个回合的公开记录。
roz view --run "$RUN"

# 根据 Roz 批次计划浏览各题。
roz view --plan "$OUT/plan.json"

# 把多套基准放进同一页。
roz view --catalog replays.json
```

目录选择、清单格式和远程访问见[回放指南](../../../docs/guides/replay.md)。修改后运行[页面测试](../../../tests/web/README.md)。
