# 冻结与评测

[自动检查](../checks/common/README.md)　启动时检查权限配置。异常处置与原生判分独立。

正式模型评测在冻结配置和启动回合时都检查权限。省略 information_access 时只开 RGB-D，显式开启 privileged、task_prior 或 trusted_code 会报错。仅本地 tabletop 测试可单列权限，脚本标签不能绕过正式评测限制。

固定任务和依赖版本，分进程执行已声明的用例，保留失败和未启动项。

## 设计思路

冻结时核对开发集和评测集。执行前检查版本指纹，由设备队列分配各例。启动后每例占用一个目录，续跑只选择未启动用例。汇总时重新核验文件摘要，分母包含所有计划用例。

## 阅读顺序

Roz C 的标准任务由[评测脚本](../../../artifacts/acceptance/libero-pro-40/reproduce.py)选择初态、创建独立源码目录、冻结计划并管理服务。自定义批次可从 [CLI](../cli.py) 的 evaluate 分支进入。两条路径都可沿 freeze、run、aggregate 阅读。

- [plan.py](plan.py) 划分、冻结与核对版本。
- [batch.py](batch.py) 加锁、调度并监督进程。
- [trial_worker.py](trial_worker.py) 启动单例宿主和策略。
- [evidence.py](evidence.py) 读取计划和封存结果，检查完整性。
- [skill_snapshot.py](skill_snapshot.py) 将选定的技能和入库证据绑定到批次，并核对开发来源。
- [report.py](report.py) 计算成功率、开销和覆盖范围。

## 接口与调用

`plan, rows = verify_results(plan_path)` 核对封存，`aggregate(plan, rows)` 产生汇总。CLI 的 `--summary` 用 `format_summary(report)` 输出封存覆盖、原生通过、全计划成功率和逐例状态。读取和汇总无需启动环境。各分母见[评测说明](../../../docs/evaluation.md)。

## 依赖方向

调度器复用运行层与记录模块。策略在单独的进程运行，终局由宿主评分。

## 验证

在仓库根目录激活虚拟环境后运行以下命令。测试使用轻量策略，预期异常用例保留在分母，修改封存产物后验证失败。

```bash
python -m unittest discover -s tests -p 'test_evaluation.py' -v
```

## 用 YAML 运行一个冻结批次

[配置样例](../../../configs/libero_pro_eval.yaml) 评测的是固定程序。它需要两项已启动的本机服务。先将服务套接字、模型 SHA256、分割阈值及开发记录根目录写入配置。后者应覆盖影响过程序设计的实际开发场景，不能只列不相关目录。用例中 seed 指 LIBERO 的初态编号，同时传给随机数初始化。默认禁止恢复仿真检查点。

```sh
roz eval --config configs/libero_pro_eval.yaml --out runs/batches/can --max-cases 1
roz eval --config configs/libero_pro_eval.yaml --out runs/batches/can --resume
roz evaluate report --plan runs/batches/can/plan.json --summary
```

- 首次启动生成 `plan.json`。之后修改配置、策略副本、运行时代码或已封存证据会阻止直接续跑。
- [schedule.py](schedule.py) 在启动前把渲染环境、模型地址和用例分配写入清单。单卡 concurrency 默认 1，增加到 2 后同卡可有两个独立会话。已启动用例不因续跑换卡。
- [parallel.py](parallel.py) 控制各名额的队列。[supervision.py](supervision.py) 启动独立用例进程，按剩余预算管理进程树、汇总账单并封存。收到中断停止新调度，已启动项保留。强制杀进程会留下未封存目录，此时拒绝将该例当作未启动。
- [trial_worker.py](trial_worker.py) 将 `restricted_program` 交给 `roz exec`。另两种策略是可信 Python 适配器，只有来源可信才允许运行。每个会话使用自己的套接字、程序限额、子目录和数据库。
- 查看 `report.json` 的 task_groups 了解每组计划数、有效原生结果、异常、未完成和成功数。有效用例成功率与全计划成功率的分母不同。throughput 统计各用例时间区间并集，忽略续跑空档。evaluation.wall_s 是逐例累计时长。

对照单任务耗时，配置只列一个设备且 `concurrency: 1`，复用相同的任务、初态、模型、传感器和预算。用不同目录封存复测，与原结果逐例比较墙钟耗时及原生判定。

在线 Codex 策略在 `policy.model_versions.codex-cli` 声明模型，可在 `policy.codex_model_config` 显式指定 `model`、`model_reasoning_effort` 和 `model_reasoning_summary`。未指定时使用冻结时的本机公开模型设置。冻结前核对声明与实际配置，之后策略用冻结配置创建会话，模型或推理强度反馈不一致时在开始推理前停止。运行中的个人 CLI 配置修改只影响下一次重新冻结。

运行 `python -m unittest tests.test_parallel tests.test_evaluation`，预期两个轻量会话执行区间重叠，续跑不改写前两例，批次文件变化后拒绝复用。
