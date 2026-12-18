# Roz · 机器人仿真与分段编程

给机械臂一个任务，先看画面，再写一段 Python 控制动作。每段结束后查看实际结果和剩余步数，再决定下一段。支持人工操作和 Coding Agent 在线规划。

[Roz C 感知修订](https://github.com/AlvinAi96/Roz/commit/518db433da70645cecba8bff7644686f17c2274e) 于 2026-12-18 00:14（北京时间）提交，增加同帧多候选比较和换视角复核。

## LIBERO-PRO 40 题

**37/40 通过（92.5%）** · 平均每题 **371.70 秒**（约 6 分 12 秒） · 平均每题 **2,446,536 Token**

| 套件 | 原生通过 | 成功率 | 平均耗时（秒/题） | 平均 Token/题 |
|---|---:|---:|---:|---:|
| Spatial | 10/10 | 100% | 279.24 | 1,679,950 |
| Object | 10/10 | 100% | 280.42 | 1,594,753 |
| Goal | 10/10 | 100% | 390.19 | 2,770,385 |
| Long | 7/10 | 70% | 536.94 | 3,741,056 |
| 总体 | 37/40 | 92.5% | 371.70 | 2,446,536 |

每题取最近一次完整运行，成功和失败均计入。单题耗时按各自的起止时间计算，包含在线决策、仿真与收尾。实验采用四路并发，未将耗时除以并发数，也未单独测量串行性能。Token 为模型回执中的输入与输出之和，包含缓存输入，不代表账单用量。

成绩合并了不同修订的实测记录。详见[逐题成绩和版本时间线](artifacts/acceptance/libero-pro-40.md) · [感知示例](artifacts/acceptance/libero-pro-40.md#两道识别题的实测画面) · [回放指南](docs/replay.md)

## 第一次运行

使用 Linux、Python 3.12，在仓库根目录打开两个终端。下面只让轻量环境向前走一步，不用显卡，不调用模型。

**终端 A** 安装并启动会话，看到本机网址后保持终端打开。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
roz run --config configs/tabletop.yaml --run runs/first-session
```

**终端 B** 读取状态，执行[示例程序](examples/first_step.py)，封存后打开回放。

```bash
source .venv/bin/activate
roz observe --run runs/first-session
roz exec examples/first_step.py --run runs/first-session
roz finish --run runs/first-session
roz view --run runs/first-session --port 0
```

观察 `steps` 从 0 变为 1。程序输出中有 `[0, 1]`，程序状态应为 PASS。示例没有设置抓取目标，子任务显示 NOT_CHECKED，终局显示 FAIL。封存后终端 A 自动退出。打开终端 B 打印的网址，查看程序、动作和画面，按 Ctrl+C 退出查看器。再次运行请换新目录。

## 用本地模型跑一次蓝罐入篮

先按[安装说明](docs/installation.md)准备 LIBERO-PRO，启动 SAM 3 和 PyRoki。把两个服务的绝对路径填到[手动配置](configs/libero_can_manual.yaml)。在已激活虚拟环境的两个终端中操作。

```bash
# 终端 A
roz run --config configs/libero_can_manual.yaml --run runs/can-local

# 终端 B，等 A 显示会话地址后再执行
roz exec examples/can_to_basket.py --run runs/can-local
roz finish --run runs/can-local
roz report --run runs/can-local
```

[这个程序](examples/can_to_basket.py) 明确指定蓝罐和篮子，用于调试传统抓放。它会根据当前画面选方向、核对抬升、测量篮口并放置。程序失败也要封存，等终端 A 退出再读报告中的 task.status。它和在线模型独立规划的成绩分开统计。

## 去哪里找结果

| 想看什么 | 位置 |
|---|---|
| 本次运行的程序和输出 | `runs/first-session/artifacts/segments/001/` 下的 program.py、stdout.txt 和 result.json |
| 哪一步出现问题 | 回放的调试页，或按编号查看 [run.sqlite](src/roz/records/README.md) 和导出的 `events.jsonl` |
| 扣了多少步、调用了几次模型 | `roz report --run runs/first-session` |
| 批次跑了几例、通过几例 | `roz evaluate report --plan <批次目录>/plan.json --summary` |
| LIBERO-PRO 40 题结果与观测 | [验收产物索引](artifacts/README.md) |

## 继续使用或开发

通用操作、工具条件及案例经验的写法见[技能规范](docs/skill-standard.md)。抓取、持物与放置的调用说明见[工具操作指南](docs/tool-guides.md)。

- 换真实物理仿真环境，先按[安装说明](docs/installation.md)准备 Robosuite 或 LIBERO-PRO，再看[任务配置](configs/README.md)。配置中的 `agent: codex` 会启动在线模型并消耗额度。
- 自己写程序，先看[接口和失败处理](docs/api.md)，再看[操作 Skill](.agents/skills/robot-use/SKILL.md)。
- 读代码，从 [cli.py](src/roz/cli.py) 到[运行层](src/roz/runtime/README.md)，沿工具名进入[感知与控制](src/roz/tools/README.md)和[环境](src/roz/envs/README.md)。

| 目录 | 内容 |
|---|---|
| `configs/`、`examples/` | 启动配置、安装锁和[示例程序](examples/README.md) |
| `skills/` | [已验证技能](skills/README.md)，由开发配置按需加载 |
| `src/roz/` | [编程策略](src/roz/agent/README.md)、运行与控制、[记忆](src/roz/memory/README.md)、[记录](src/roz/records/README.md)、[评测](src/roz/eval/README.md)、[回放](src/roz/web/README.md) |
| `tests/`、`scripts/` | 模块回归和离线复核脚本 |
| `runs/`、`artifacts/` | 本地生成的运行目录、验收图片和证据索引 |
| `docs/` | 安装、技术接口、评测和来源说明 |

[开发约定](AGENTS.md) · [来源与依赖](docs/provenance.md) · [MIT 许可](LICENSE)
