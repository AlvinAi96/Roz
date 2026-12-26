# 模型工具

## 模块职责

这里汇总四套基准可以提供给模型的工具。每套基准只开放自己配置的那一部分。

## 按用途查工具

按用途找行，按臂型找列。点类别看分工，点具体目录查工具的输入、输出和源码。

| 类别 | 一句话说明 | 单臂 `single` | 多臂 `multi` | 共用 `common` |
|---|---|---|---|---|
| [感知](perception/README.md) | 从当前画面定位目标，测量可见表面。 | — | — | [取图与测量](perception/common/README.md) |
| [规划](planning/README.md) | 试算抓取位姿、落点和路径，不下发动作。 | [抓取与路径](planning/single/README.md) | [双臂预检](planning/multi/README.md) | [几何与避障](planning/common/README.md) |
| [操作](action/README.md) | 驱动机器人，报告实际执行量和停止原因。 | [抓放与跟踪](action/single/README.md) | [选臂与协作](action/multi/README.md) | [底盘与躯干](action/common/README.md) |
| [检查](verification/README.md) | 用观测和动作反馈核对目标、抓持与放置。 | [持物证据](verification/single/README.md) | — | [结果核对](verification/common/README.md) |

`—` 表示当前没有独立目录。`common` 表示逻辑不依赖臂数，具体基准仍需显式启用。

## 哪些工具能调用

模型通过 `robot(command, payload)` 发请求。先看[基准配置](../../../configs/README.md)中的 `tools.json`，再看[适配器](../benchmarks/README.md)和当次声明。`observe` 等入口在不同基准接收的参数可能不同。计划、结束等会话命令见[混合策略](../../../docs/development/policy-standard.md)。

## 新增工具

1. 按用途和臂型选目录。共用计算放[内部函数](../functions/README.md)，平台专有控制留在对应适配器。
2. 更新参数校验、分派与目标基准的 `tools.json`。核对权限、动作预算和拒绝回执。
3. 在所属目录的表格登记工具、用途、输入和输出，链接实际实现。新建目录时补上级导航和本页入口。
4. 对照[扩展规范](../../../docs/development/extension-guide.md)补[调用示例](../../../docs/guides/tool-guides.md)与[测试](../../../tests/README.md)，验证其他基准仍拒绝未授权操作。

## 独立服务

[SAM 3](perception/common/sam3_service.py) 做分割，[PyRoki](planning/single/pyroki_service.py) 算逆解，[VLA](action/single/vla_service.py) 预测动作。服务单独安装，动作经宿主下发。见[安装说明](../../../docs/guides/installation.md)。
