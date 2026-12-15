# 只读回放

在浏览器中检查历史运行的画面、程序、检查结果和预算。

## 设计思路

查看器从磁盘读取快照与事件。一张页面展示执行视频、历史计划、程序、检查及工具统计。进程被中断时结合监督记录展示最后进度，运行结束后才展示可用的终局摘要。只公开允许访问的文件。字段语义及诊断步骤见[回放阅读指南](../../../docs/replay.md)。

## 阅读顺序

从 [CLI](../cli.py) 的 view 分支进入 serve，按 /api/state、/api/events、/api/terminal 查找数据来源。

- [server.py](server.py) 启动本机 HTTP 服务并提供数据接口。
- [batch.py](batch.py) 核验封存结果并建立批次和单例的访问入口。
- [templates/index.html](templates/index.html) 定义页面，[viewer.js](templates/viewer.js) 刷新已保存的运行记录。
- [timeline.js](templates/timeline.js) 根据计划修订和程序事件重建阶段区间，[timeline-view.js](templates/timeline-view.js) 从视频帧同步选中的阶段、程序和证据。[tool-table.js](templates/tool-table.js) 渲染可排序的工具统计。
- [playback.js](templates/playback.js) 按分支和检查点筛选回放帧，[evidence.js](templates/evidence.js) 关联观测、检查和程序。

## 接口与调用

运行 `roz view --run runs/first-session --port 0`，打开打印的网址。对应 Python 入口是 `serve(root, port=0)`，其中 root 指向已有运行目录。按 Ctrl+C 退出。

需要一次查看多个用例时，运行 `roz view --plan /path/to/plan.json --demos artifacts/demos --port 0`。批次首页进入单例回放。单例 `api/replay` 提供初态、基准任务、总用时和可选媒体索引。索引需与封存成绩及视频摘要匹配。`--demos` 可省略，页面可回看保存的观测图和程序。

## 依赖方向

页面通过 HTTP 读取宿主公开的记录，不持有环境对象。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期强制中止后仍能看到最后存下的进度和完整事件。

```bash
python -m unittest discover -s tests -p 'test_viewer.py' -v
node --test tests/test_playback.cjs tests/test_timeline.cjs
```

## 从失败追到原图

先按诊断环节筛选，选择事件跳到它发生的动作步，或打开所关联的程序。展开「原始取证、分支和事件」，可以核对抓取和放置检查引用的原帧，以及测量的掩码、深度和点云。没有封存视频时，观测回放沿最终分支选取画面，父路径只播放到存档时刻。

[pages.py](pages.py) 提供固定页面和静态文件。浏览器读入封存事件后停止刷新。原生评分在宿主结束后显示。
