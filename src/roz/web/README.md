# 只读回放

在浏览器中检查历史运行的画面、程序、检查结果和预算。

## 设计思路

查看器从磁盘读取快照与事件。进程被中断时结合监督记录展示最后进度，运行结束后才展示可用的终局摘要。只公开允许访问的文件。

## 阅读顺序

从 [CLI](../cli.py) 的 view 分支进入 serve，按 /api/state、/api/events、/api/terminal 查找数据来源。

- [server.py](server.py) 启动本机 HTTP 服务并提供数据接口。
- [batch.py](batch.py) 核验封存结果并建立批次和单例的访问入口。
- [templates/index.html](templates/index.html) 定义页面，[viewer.js](templates/viewer.js) 填入运行、图像和统计。
- [playback.js](templates/playback.js) 按分支和检查点筛选回放帧，[evidence.js](templates/evidence.js) 关联观测、检查和程序。

## 接口与调用

运行 `roz view --run runs/first-session --port 0`，打开打印的网址。对应 Python 入口是 `serve(root, port=0)`，其中 root 指向已有运行目录。按 Ctrl+C 退出。

需要一次查看多个用例时，运行 `roz view --plan /path/to/plan.json --demos artifacts/demos --port 0`。`--demos` 可省略。批次首页显示已封存结果，点击任一用例的「查看后台过程」进入该例调试视图。

## 依赖方向

页面通过 HTTP 读取宿主公开的记录，不持有环境对象。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。预期强制中止后仍能看到最后存下的进度和完整事件。

```bash
python -m unittest discover -s tests -p 'test_viewer.py' -v
node --test tests/test_playback.cjs
```

## 从失败追到原图

演示视图沿当前分支回放。恢复前的父路径只播放到存档时刻，调试视图可回看所有分支。画面按固定间隔播放，实际耗时见运行记录。

在调试视图选择分支和事件。抓取和放置检查会列出实际引用的相机帧，也可打开该次测量的掩码、深度和点云。“本段程序”来自提交的脚本，预算显示当前累计步数。恢复事件列出来源分支和检查点编号。

[pages.py](pages.py) 提供固定页面和静态文件。浏览器读入封存事件后停止刷新。原生评分在宿主结束后显示。
