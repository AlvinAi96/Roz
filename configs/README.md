# 配置入口

## 模块职责

在这里选择模型、任务、初态、预算和允许使用的工具。每套基准的 JSON 配置放在各自的目录中，[本地练习](#本地练习)用的 YAML 统一放在 [configs/examples/](examples/)。

从仓库根目录执行。以下命令只读配置，不启动仿真或模型。

```bash
# 查看四套基准的模型、推理强度、调用模式和时间上限。
roz config

# 查看 RoboTwin 的配置路径、执行预算、臂型和模型可用操作。
roz config robotwin

# 按顺序列出 RoboTwin 的任务编号、任务名和起始种子。
python -m scripts.benchmarks robotwin
```

## 改什么，去哪里

[policy.json](policy.json) 控制模型、推理强度和默认模式。`hybrid` 允许直接调用和短程序，`tool_only` 允许直接调用，`code_only` 只开放短程序。允许直接调用且基准提供只读查询时，也可用 `batch` 一次提交最多 6 项查询。三种模式都保留 `observe`、`plan` 和 `finish`。

评测默认使用 `medium` 推理强度。开发会话的 Fast 设置不会传给评测进程。见[配置隔离测试](../tests/agent/test_codex_policy.py)。

### 换模型

1. 在 policy.json 里把 `model` 改成当前 Codex 账号可用、能看图和调用工具的模型名。需要调整推理强度时改 `model_reasoning_effort`。
2. 执行 `roz config robodojo`，检查输出中的 `policy`。这个命令只读配置。用新目录试跑一题，核对实际模型回执。不同模型的成绩和用量分开统计。

### 改单套基准

| 基准 | 预算和初态（`run.json`） | 任务（`tasks.json`） | 工具授权（`tools.json`） |
|---|---|---|---|
| LIBERO-PRO | [控制步、调用次数、时间、GPU](libero/run.json) | [用例与种子](libero/tasks.json) | [单臂](libero/tools.json) |
| RoboTwin | [双臂调用、起始种子](robotwin/run.json) | [任务顺序](robotwin/tasks.json) | [双臂](robotwin/tools.json) |
| RoboDojo | [调用、帧与动作等待](robodojo/run.json) | [固定指令](robodojo/tasks.json) | [双臂](robodojo/tools.json) |
| BEHAVIOR | [步数、候选实例和自检实例](behavior/run.json) | [抓取目标](behavior/tasks.json) | [移动双臂](behavior/tools.json) |

[复现 BEHAVIOR](../docs/benchmarks/behavior.md#复现) 时保留 `seeds` 的 1–25，用 `formal --max-cases 10` 选取两项抓取各自的实例 1–5。`smoke_seed` 为 26，自检不计分。

例如，想把双臂单题调用上限改为 24，在 robotwin/run.json 把 `limits.calls` 改为 `24`，再运行 `roz config robotwin`。它只影响新会话。调整任务数量后用 `python -m scripts.benchmarks --custom` 查看开发清单。

- 临时指定模式用 `ROZ_POLICY_MODE=tool_only roz config robotwin`。评测计划显式指定的环境优先，其次是启动环境，最后读取默认模式。LIBERO 的 `--gpu`、RoboTwin 的 `--seed` 可覆盖各自默认值。
- `tools.json` 只能启用已实现且臂型匹配的操作。`skill_requires` 是本套指引的必备操作。增加新实现见[扩展清单](../docs/development/extension-guide.md)。
- 修改配置后创建新评测目录。RoboDojo 的指令、布局和上游协议另有[固定清单](../scripts/robodojo/protocol/README.md)。正式报告保留原配置和执行版本。

## 本地练习

以下 YAML 供本地会话或程序练习使用。见[示例](../examples/README.md)和[原生依赖](requirements-native.lock.txt)。开发建议用可编辑安装，修改仓库内的配置后重启命令即可。

| YAML 名称 | 一句话介绍 |
|---|---|
| [`tabletop.yaml`](examples/tabletop.yaml) | 无需显卡或在线模型即可练习启动会话和执行程序，修改 `seed` 和 `limits` 调整初态和执行预算。 |
| [`libero_manual.yaml`](examples/libero_manual.yaml) | 手动操作 LIBERO-PRO 或逐段执行程序，按本机环境设置 `sam3_socket`、`pyroki_socket` 和 `render.gpu`。 |
| [`libero_programs.yaml`](examples/libero_programs.yaml) | 在多个初态下评测固定的 Python 程序，修改 `cases`、`policy.file` 和 `devices` 指定用例、程序和运行设备。 |
| [`libero_agent.yaml`](examples/libero_agent.yaml) | 由在线模型执行 LIBERO-PRO 任务，修改 `backend`、`seed` 和 `limits` 选择任务、初态和预算，运行会消耗模型额度。 |

用 `roz run --config` 启动单个会话。固定程序批次用 [`roz eval --config`](../docs/guides/evaluation.md#本地走一遍)，修改配置后请新建批次，原批次只能按原配置续跑。
