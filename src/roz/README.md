# Roz 源码导航

## 模块职责

四套基准都先给模型任务指令和首轮相机画面。模型选择工具或提交一段短程序，运行时检查权限和预算。测量可以只返回数值，运动后通常还会提供新画面。评分由各基准独立完成。

第一次读源码，可以从[一次移动抓取](../../docs/architecture.md#2-跟一次抓取)开始，对着图看每个函数收到什么、返回什么。

## 项目入口

| 脚本名称 | 负责做什么 |
|---|---|
| [`__init__.py`](__init__.py) | 提供 Roz 的版本号。 |
| [`__main__.py`](__main__.py) | 让 `python -m roz` 和 `roz` 使用相同的命令入口。 |
| [`cli.py`](cli.py) | 解析命令，启动会话、执行程序、查看配置或评测报告。 |
| [`settings.py`](settings.py) | 读取并校验[用户配置](../../configs/README.md)，确定模型、预算和基准目录。 |
| [`contracts.py`](contracts.py) | 定义检查结果和常用数据类型，校验数值与向量。 |

## 一条指令怎样执行

```text
任务原句 + 第一帧 → 模型 → Policy 检查请求 → 当前基准的适配器
                       ↑                         ↓
                   公开反馈 ← 相机和本体读数 ← 控制器
```

例如模型收到“把黑碗放到盘子上”。先通过[感知工具](tools/perception/README.md)定位碗，再提交抓取程序。夹爪闭合后，模型看新图，决定继续搬运还是调整抓取。结束后，宿主单独读取仿真判定。

## 改哪里

- **四套都用**　模型通信在 [agent](agent/README.md)，请求校验在 [runtime/policy](runtime/policy/README.md)。
- **只跟硬件有关**　相机安装、夹爪偏移、关节换算放在 [robots](robots/README.md)。
- **只跟某套环境有关**　配置检查、传感器接入、动作格式和本地判据放在 [benchmarks](benchmarks/README.md) 对应目录。
- **只想调参数**　改 [configs](../../configs/README.md)，用 `roz config <基准名>` 核对。

## 按问题找目录

| 想了解什么 | 入口 |
|---|---|
| 每套基准用什么机器人、接受什么命令？ | [基准适配器](benchmarks/README.md) |
| 模型看到了哪些指令和图片？ | [操作指引](skills/README.md) · [模型通信](agent/README.md) |
| 怎么定位目标、算路径和执行抓取？ | [工具](tools/README.md) · [共用函数](functions/README.md) |
| 谁会拦住越权、超时或偏离路径的操作？ | [运行时检查](checks/README.md) |
| 一条指令怎样变成机器人动作？ | [运行时](runtime/README.md) · [仿真环境](envs/README.md) |
| 任务做到哪一步了，能否使用历史经验？ | [任务记忆](memory/README.md) |
| 怎样追查失败原因？ | [运行记录](records/README.md) · [回放页](web/README.md) |
| 如何跑评测？ | [单臂批次](eval/README.md) · [四套评测脚本](../../scripts/README.md) |

[开发规范](../../AGENTS.md) · [新增能力](../../docs/development/extension-guide.md) · [测试](../../tests/README.md)
