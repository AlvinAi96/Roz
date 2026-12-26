# Roz

Roz 让机器人在仿真中按自然语言指令完成操作。模型可以直接调用工具，也可以写一段受限 Python 连续执行动作。需要新画面或遇到异常时，模型再决定下一步。

## 看实验

[四套基准总览](docs/benchmarks/README.md)　[LIBERO-PRO](docs/benchmarks/libero.md)　[RoboTwin](docs/benchmarks/robotwin.md)　[RoboDojo](docs/benchmarks/robodojo.md)　[BEHAVIOR](docs/benchmarks/behavior.md)

## 本地试跑

Linux、Python 3.12。下面的示例只走一步，无需显卡或在线模型。

在仓库根目录启动会话，保持终端打开。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
roz run --config configs/tabletop.yaml --run runs/first
```

另开终端，在同一目录执行。

```bash
source .venv/bin/activate
roz observe --run runs/first
roz exec examples/first_step.py --run runs/first
roz finish --run runs/first
roz report --run runs/first
roz view --run runs/first --port 0
```

打开终端打印的本地地址。步数从 0 变为 1，程序返回 PASS。示例没有完成抓取，终局为 FAIL。再次运行请换新目录。

## 继续使用

| 需要做什么 | 从这里开始 |
|---|---|
| 安装仿真环境、运行任务 | [安装](docs/installation.md) · [配置](configs/README.md) · [评测入口](scripts/README.md) |
| 写程序、看回放 | [接口](docs/api.md) · [示例](examples/README.md) · [回放](docs/replay.md) |
| 扩展工具、函数、Skill 或基准 | [开发约定](AGENTS.md) · [扩展规范](docs/extension-guide.md) · [信息边界](docs/information-access.md) |
| 验证改动 | [测试](tests/README.md) · [检查清单](src/roz/checks/README.md) |

[贡献者](CONTRIBUTORS.md) · [来源与依赖](docs/provenance.md) · [MIT 许可](LICENSE)
