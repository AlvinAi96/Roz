# 运行与复核

## 模块职责

列出任务，启动各套仿真，保存并核验执行结果。

在仓库根目录运行。查看清单无需启动仿真或模型。

```bash
# 让 Python 优先加载当前分支的源码。
export PYTHONPATH="$PWD/src:$PWD"

# 统计四套基准各有多少个回合。
python -m scripts.benchmarks

# 按顺序列出 LIBERO-PRO 的任务编号、任务名和初始种子。
python -m scripts.benchmarks libero

# 以 JSON 格式输出四套基准的完整任务清单。
python -m scripts.benchmarks --json
```

## 按基准找入口

| 目录 | 启动 | 复核 |
|---|---|---|
| [LIBERO-PRO](libero/README.md) | [冻结单题、启动服务](libero/run.py) | [录像](libero/render.py) · [初态](libero/audit_initial_states.py) · [持物](libero/audit_hold.py) |
| [RoboTwin](robotwin/README.md) | [双臂单题](robotwin/run.py) | [关节回放](robotwin/replay.py) · [逆解](robotwin/check_ik.py) |
| [RoboDojo](robodojo/README.md) | [协议校验、自检和正式任务](robodojo/run.py) | [中断](robodojo/incident.py) · [三视角录像](robodojo/render.py) |
| [BEHAVIOR](behavior/README.md) | [分批执行](behavior/run.py) · [环境复现](behavior/reproduce/README.md) | [回合记录](behavior/episode.py) · [判据和清单](behavior/protocol.py) |
| [通用复核](review/README.md) | 导出观测、核查模型与检查点 | 只读取已保存的运行记录 |

先核对[配置](../configs/README.md)和[信息边界](../docs/development/information-access.md)，再按各自说明启动。在线回合会消耗额度。大文件和运行目录放到仓库外，结果按[实验目录](../docs/benchmarks/README.md)的统一格式记录。
