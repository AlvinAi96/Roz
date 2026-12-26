# 本地回放页面

用 `roz view --run "$RUN"` 看单例，用 `roz view --plan "$OUT/plan.json"` 看批次。[回放操作](../../../docs/guides/replay.md)

| 改动 | 入口 |
|---|---|
| 本地请求和可下载文件 | [server.py](server.py) |
| 批次、单例和封存核验 | [batch.py](batch.py) |
| 页面数据、布局和样式 | [pages.py](pages.py) · [模板](templates/index.html) · [样式](templates/viewer.css) |
| 录像定位与执行时间线 | [playback.js](templates/playback.js) · [timeline.js](templates/timeline.js) |
| 证据与工具统计 | [evidence.js](templates/evidence.js) · [tool-table.js](templates/tool-table.js) |

新字段先核对在线和封存后的可见范围。在线页面不得返回评分、检查点或私有文件。缺失的时长与用量保留为空。

修改后从仓库根目录运行 `node --test tests/web/test_playback.cjs tests/web/test_timeline.cjs`。用一例带录像、一例无录像的记录检查跳转、暂停和异常提示。
