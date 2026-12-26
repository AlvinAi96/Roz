# Roz

Roz 让模型根据自然语言指令操控仿真机器人。它要解决的问题是，单臂、双臂和移动双臂怎样共用一套决策方式，同时保留各自的传感器、控制器和评分规则。

**一次决策可以做多少事？** 模型可以查询一个像素、批量比较多个候选，也可以写一小段受限 Python 连续操作。遇到跟踪异常或证据不足就停下复查。模型自主结束，宿主独立判分。

- [看决策过程](docs/development/policy-standard.md) · [核对可用信息](docs/development/information-access.md)
- [跑第一个示例](examples/quickstart.ipynb) · [改配置](configs/README.md) · [看源码](src/roz/README.md) · [查文档](docs/README.md)

## 第一次运行

在 Linux 和 Python 3.12 下，从仓库根目录执行。这个示例只用 CPU，无需模型账号。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
roz config
mkdir -p runs
OUT=$(mktemp -d)/batch
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
roz evaluate run --plan "$OUT/plan.json"
roz evaluate report --plan "$OUT/plan.json" --summary
```

预期两行都是 `completed`，各走一步。因为[程序](examples/first_step.py)只检查步数，抓取任务的终局均为 `FAIL`。想逐步观察或回放，见[示例说明](examples/README.md)。

## 机器人评测

本机原生评测使用 NVIDIA RTX 4090（24 GB）。各套环境独立安装，硬件需求随仿真器和感知服务变化。在线决策需要已登录的 Codex CLI，会消耗模型额度。见[安装与依赖](docs/guides/installation.md)。

| 基准 | 机器人 | 范围 | 本版成功率 |
|---|---|---|---|
| [LIBERO-PRO](docs/benchmarks/libero.md) | Panda 单臂 | 4 组 × 10 题 | 待核验 |
| [RoboTwin](docs/benchmarks/robotwin.md) | Aloha 双臂 | Clean 50 题 | 待核验 |
| [RoboDojo](docs/benchmarks/robodojo.md) | X5 双臂 | 4 类 34 题 | 待核验 |
| [BEHAVIOR](docs/benchmarks/behavior.md) | R1 Pro 移动双臂 | 2 个抓取目标 × 25 个初态 | 待核验 |

[实验总览](docs/benchmarks/README.md)按本地口径报告。各套任务、初态和判据不同，分别看结果。

## 从哪里改

| 想做什么 | 入口 |
|---|---|
| 改模型、预算、任务、工具授权 | [configs](configs/README.md) |
| 加工具、内部函数、Skill 或基准 | [扩展说明](docs/development/extension-guide.md) · [开发约定](AGENTS.md) |
| 启动仿真、重放、核验记录 | [scripts](scripts/README.md) |
| 选回归用例 | [tests](tests/README.md) |
| 查代码、数据和依赖来源 | [来源说明](docs/development/provenance.md) · [许可证](LICENSE) |
