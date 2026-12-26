# 模型工具

模型通过 `robot(command, payload)` 选择操作。每个基准只声明本次允许的操作。

## 从哪找

| 类别 | 共用 | 单臂 | 多臂 |
|---|---|---|---|
| [感知](perception/README.md) | [深度、分割、候选](perception/common/README.md) | — | — |
| [规划](planning/README.md) | [放置几何](planning/common/README.md) | [抓取与路径](planning/single/README.md) | [双臂预检](planning/multi/README.md) |
| [操作](action/README.md) | — | [抓放与跟踪](action/single/README.md) | [协同搬运](action/multi/README.md) |
| [验证](verification/README.md) | [抓放证据](verification/common/README.md) | [动作反馈](verification/single/README.md) | — |

表中只列共用代码树已有的目录。平台专属操作从[各基准入口](../benchmarks/README.md)查。预算和权限由[宿主检查](../checks/README.md)强制执行。

## 如何增加

1. 先看能否复用[内部函数](../functions/README.md)。按操作的主要作用和臂型选目录。
2. 为目标基准添加参数校验、处理函数和 `tools.json` 白名单。确认其他基准仍拒绝。
3. 写明单位、坐标系、预算消耗和失败回执。更新上表、所属 README 和[调用示例](../../../docs/guides/tool-guides.md)。
4. 按[扩展规范](../../../docs/development/extension-guide.md)测试直接调用、批量查询和受限程序。

## 独立服务

[SAM 3](perception/common/sam3_service.py) 做分割，[PyRoki](planning/single/pyroki_service.py) 算逆解，[VLA](action/single/vla_service.py) 返回候选动作。服务单独安装，控制指令统一经过宿主。见[安装](../../../docs/guides/installation.md)。
