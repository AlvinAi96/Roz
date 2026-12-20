# 当前验收产物

| 想看什么 | 入口 |
|---|---|
| LIBERO-PRO 40 题 | [逐题成绩、前后对照图与复现步骤](acceptance/libero-pro-40.md) |
| RoboTwin Clean 50 题 | [逐题成绩与视频](../docs/robotwin-clean-50.md) · [动作程序](acceptance/robotwin-clean-50/programs) · [统计与哈希](acceptance/robotwin-clean-50/results.json) |

## LIBERO-PRO 后台过程

在保存了完整封存批次的机器上，用一条命令打开批次首页。

```sh
roz view --plan /path/to/batch/plan.json --port 0
```

复制命令输出的 `viewer` 网址到浏览器。打开任一用例，阶段、程序和诊断在同一张页面。可按录制动作步定位，也可展开原始图像、深度和点云。工具统计提供次数与计时排序。见[回放阅读指南](../docs/replay.md)。

## 离线核验

在仓库根目录用安装了当前源码的虚拟环境执行。以下操作不调用在线模型，不启动仿真，也不写入历史批次。

```bash
R=artifacts/acceptance/libero-pro-40
python3 "$R/check_latest.py"
PYTHONPATH="$PWD/src" .venv/bin/python "$R/verify_archive.py"
```

第一条命令核对公开任务、结果和 Token 表并重新计算统计。第二条按评测时相同的算法检查当前运行指纹，覆盖运行包的 Python、网页资源及通用操作 Skill。它不覆盖外部依赖、权重、驱动和模型服务。若指纹不符，请先核对代码差异，保留原有基准与摘要。

持有原始封存时，将合并表引用的全部 `plan.json` 路径作为参数一次传入。当前表使用七份计划，包括中断后另行封存的批次。以各自的计划 ID 匹配，顺序不限。下例假设每份计划放在独立子目录，目录只包含这七个批次。

```bash
PYTHONPATH="$PWD/src" .venv/bin/python "$R/verify_archive.py" /path/to/sealed/*/batch/plan.json
```

校验器先核对每份计划、用例和封存文件摘要，再按合并表检查实际选取的 40 个结果、350 段程序与提交请求、模型用量、动作数和原生终局。遗漏或重复计划会报错。核验历史数据不意味着重新执行能产生相同轨迹或耗时。新跑的评测使用自己的计划和结果，请按[首页指引](../README.md#3-看成绩和可视化回放)查看。
