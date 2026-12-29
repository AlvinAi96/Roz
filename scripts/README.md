# 运行与复核

## 模块职责

- **列出任务**　查看各套基准的回合数，或按基准列出任务顺序和初始种子。
- **启动仿真**　使用各基准目录下的 `run.py` 启动仿真并执行任务。
- **保存并核验执行结果**　各套基准独立维护记录和核验脚本，按各自的判据检查任务是否完成。
- **通用复核**　使用 `scripts/review/` 下的脚本导出观测回放、复查中断的回合，并核对模型文件和检查点。

在仓库根目录运行。查看清单无需启动仿真或模型。

```bash
# 让 Python 优先加载当前分支的源码。
export PYTHONPATH="$PWD/src:$PWD"

# 查看四套基准的默认清单大小。
python -m scripts.benchmarks

# 按顺序列出 LIBERO-PRO 的任务编号、任务名和初始种子。
python -m scripts.benchmarks libero

# 以 JSON 格式输出四套基准的完整任务清单。
python -m scripts.benchmarks --json
```

[BEHAVIOR](behavior/README.md) 默认列出 50 回合。本次只跑前 10 回合，两项抓取各 5 回合。四套实测清单见[复现实验](../docs/benchmarks/README.md#复现实验)。

先核对[配置](../configs/README.md)和[信息边界](../docs/development/information-access.md)，再按各自说明启动。在线回合会消耗额度。大文件和运行目录放到仓库外，结果按[实验目录](../docs/benchmarks/README.md)的统一格式记录。
