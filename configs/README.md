# 配置入口

## 模块职责

在这里选择模型、任务、初态、预算和允许使用的工具。每套基准单独配置。

从仓库根目录执行。以下命令只读配置，不启动仿真或模型。

```bash
roz config
roz config robotwin
python -m scripts.benchmarks robotwin
```

第一条看四套默认值。第二条列出路径、模式、预算、臂型和模型可用操作。第三条列出任务顺序与起始种子。

## 改什么，去哪里

[policy.json](policy.json) 控制模型、推理强度和默认模式。`hybrid` 允许单次工具与短程序，`tool_only` 只开放直接调用，`code_only` 只开放短程序。首次观察、计划和结束仍由会话管理。

评测默认使用 `medium` 推理强度。开发会话的 Fast 设置不会传给评测进程。见[配置隔离测试](../tests/agent/test_codex_policy.py)。

### 换模型

1. 在 [policy.json](policy.json) 里把 `model` 改成当前 Codex 账号可用、能看图和调用工具的模型名。需要调整推理强度时改 `model_reasoning_effort`。
2. 执行 `roz config robodojo`，检查输出中的 `policy`。这个命令只读配置。用新目录试跑一题，核对实际模型回执。不同模型的成绩和用量分开统计。

### 改单套基准

| 基准 | 预算和初态 | 任务 | 工具授权 |
|---|---|---|---|
| LIBERO-PRO | [动作、程序、时间、GPU](libero/run.json) | [用例与种子](libero/tasks.json) | [单臂](libero/tools.json) |
| RoboTwin | [双臂调用、起始种子](robotwin/run.json) | [任务顺序](robotwin/tasks.json) | [双臂](robotwin/tools.json) |
| RoboDojo | [调用、帧与动作等待](robodojo/run.json) | [固定指令](robodojo/tasks.json) | [双臂](robodojo/tools.json) |
| BEHAVIOR | [步数、正式及自检种子](behavior/run.json) | [抓取目标](behavior/tasks.json) | [移动双臂](behavior/tools.json) |

例如，想把双臂单题调用上限改为 24，在 [robotwin/run.json](robotwin/run.json) 把 `limits.calls` 改为 `24`，再运行 `roz config robotwin`。它只影响新会话。调整任务数量后用 `python -m scripts.benchmarks --custom` 查看开发清单。

- 临时指定模式用 `ROZ_POLICY_MODE=tool_only roz config robotwin`。评测计划显式指定的环境优先，其次是启动环境，最后读取默认模式。LIBERO 的 `--gpu`、RoboTwin 的 `--seed` 可覆盖各自默认值。
- `tools.json` 只能启用已实现且臂型匹配的操作。`skill_requires` 是本套指引的必备操作。增加新实现见[扩展清单](../docs/development/extension-guide.md)。
- 修改配置后创建新评测目录。RoboDojo 的指令、布局和上游协议另有[固定清单](../scripts/robodojo/protocol/README.md)。正式报告保留原配置和执行版本。

## 本地练习

[一步动作](tabletop.yaml) · [手动操作](libero/manual.yaml) · [固定程序](libero/programs.yaml) · [在线模型](libero/agent.yaml)

这些 YAML 供本地会话或程序练习使用。见[示例](../examples/README.md)和[原生依赖](requirements-native.lock.txt)。开发建议用可编辑安装，修改仓库内的配置后重启命令即可。
