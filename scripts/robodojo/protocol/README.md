# RoboDojo 协议文件

## 模块职责

保存上游任务、资产和执行代码的校验值。运行前逐项比对，防止评测中途换版本。

| 文件 | 固定内容 |
|---|---|
| [revisions.json](revisions.json) · [tasks.json](tasks.json) · [layouts.json](layouts.json) | 上游版本、指令摘要和初态 |
| [assets.json.gz](assets.json.gz) · [bench.json](bench.json) · [compat.json](compat.json) | 数据与依赖文件校验 |
| [bench.patch](bench.patch) · [compat.patch](compat.patch) · [curobo.yml.in](curobo.yml.in) | 宿主适配和规划器模板 |
| [protocol.txt](protocol.txt) · [sim.txt](sim.txt) | 两个解释器的包版本 |
| [sensor_policy.json](sensor_policy.json) | 本项目评测实现的源码摘要 |

日常改预算或工具授权看[用户配置](../../../configs/README.md)。改执行代码后先审查差异，按[运行说明](../README.md)更新源码摘要。每份工作目录单独保存生效配置。
