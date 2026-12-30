# 回放页面测试

## 模块职责

检查回放和调试页面，确认浏览器只能读获准的内容。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行回放和调试页面的 Python 测试。
python -m unittest discover -s tests/web -v

# 单独检查批次页面跳转、视频分段读取和异常中断后的显示。
python -m unittest discover -s tests/web -p 'test_viewer.py' -v
```

页面交互另外执行 `node --test tests/web/*.cjs`。单独执行时把通配符换成下表文件名。

| 文件 | 核对内容 |
|---|---|
| [test_catalog.py](test_catalog.py) | 验证跨批次清单、媒体摘要、分段读取、本地字体、回执脱敏和报告内容 |
| [test_replay.cjs](test_replay.cjs) | 核对预算、视频片段、计划版本、送达图片和 Agent 行的 Token 归属 |
| [test_requests.py](test_requests.py) | 检查请求与回执配对、终局隔离、脱敏、图片校验和文件访问范围 |
| [test_requests.cjs](test_requests.cjs) | 验证多次调用、无动作请求与部分执行提示 |
| [test_terminal_ui.py](test_terminal_ui.py) | 封存前隐藏终局，离线展示完整证据 |
| [test_viewer.py](test_viewer.py) | 检查批次路由、视频分段读取和异常终止页面 |
| [test_playback.cjs](test_playback.cjs) | 重建存档分支，跳过不可确认的画面 |
| [test_timeline.cjs](test_timeline.cjs) | 验证计划修订、阶段归属和缺失耗时 |
