# 冻结、评测与成本

四套基准的运行入口见[脚本](../../scripts/README.md)，成绩和复现条件见[实验](../benchmarks/README.md)。文中 `roz evaluate` 命令只演示单臂批次流程。

## 失败后怎么复核

先对照任务原句、模型当时看到的画面和动作回执，确认机器人做到了哪一步，再查看仿真器的评分依据。保留原始判定，人工复核意见另记。

| 分类 | 怎么判断 | 接下来做什么 |
|---|---|---|
| 判据差异 | 画面显示机器人已完成指令，但评分还要求特定朝向、距离或停机时机 | 标出录像时间，保存关键帧。不要把指令未说明的条件写进策略 |
| 语义待定 | 指令指代不清，或画面看不出物体是否放稳 | 写明疑点，保留各个视角的画面供人工复核 |
| 执行未完成 | 从画面或动作记录能确认抓错、漏做或中途掉落 | 用[检查点](../../src/roz/runtime/checkpoint/README.md)验证通用修复，再从原初态复测，保留修改前后的记录 |

四套基准的失败分类和逐题记录见[实验结果](../benchmarks/README.md#失败回合怎么复核)。

### 如何报告复核结果

- **并列展示。** 用环境原判做同口径比较。复核结果单列，注明看过哪些回合、如何判断、哪些结论沿用原判。
- **保留证据。** 判定有分歧时，附上任务原句、录像时间点和判据差异。画面不足以判断时标记为待复核。
- **检查误判。** 只复核失败回合会漏掉误判为成功的情况。后续可按任务类型随机抽查通过回合，先看指令和录像，再看原判。单列抽样数量和分歧，避免把抽样结果当作全量评分。

[SimAudit 图 4](https://arxiv.org/html/2611.25179v1#S4.F4) 展示了两种情况。机器人没碰到铃却被判成功，订书机已放到垫上却因朝向偏差被判失败。[OpenVLA 社区复现](https://github.com/Escapist-coder/OpenVLA-Libero-Reproduction-Finetune#-evaluation-results)则在同一组 LIBERO Spatial 回合上并列报告自动判定和人工评分。

## 改完策略怎么测

1. 先[检查是否使用了特权信息](../development/information-access.md#如何检查是否使用了特权信息)，确认策略没有借助仿真器的隐藏数据或评分来决定动作。
2. 先测退步明显的基准。当前优先 RoboTwin、RoboDojo，再看 LIBERO-PRO，最后跑 BEHAVIOR。资源充足时可并行。修改移动底盘或夹爪时，在全测前先运行 [R1 Pro 专项测试](../../tests/native/README.md)。
3. 另选一小批未参与调试的初态，让新旧策略各跑一次。保持模型、预算和观测权限一致，比较成功率、完整耗时和 Token。全测前冻结版本，检查点调试和开发复测结果不计入正式成绩。

计划参加 RoboDojo 官方评测时，遵守 [Agent Track 规则](https://robodojo-benchmark.com/leaderboard/agent-rule)。本地布局的回放也不得用于调参、选择方案或迭代参赛代码。

## 本地走一遍

用轻量场景验证冻结、执行、封存和报告。无需模型或权重。`runs` 是样例声明的开发记录目录。

```bash
# 创建样例配置中声明的开发记录目录。
mkdir -p runs
# 为本次评测分配独立的输出目录。
OUT=$(mktemp -d)/tabletop
# 固定任务、初态、代码版本和评测配置。
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
# 核对当前环境和文件是否符合冻结计划。
roz evaluate verify --plan "$OUT/plan.json"
# 执行计划中的两条样例并封存结果。
roz evaluate run --plan "$OUT/plan.json"
# 汇总这批任务的执行状态和成绩。
roz evaluate report --plan "$OUT/plan.json" --summary
# 查看第一个样例的单回合报告。
roz report --run "$OUT/cases/fixture101/run"
```

预期两例均为 `completed`，各走一步后终局为 `FAIL`。示例只检查动作、封存和统计。遇到 `policy_error` 先查用例目录中的 `policy-stderr.txt`。

运行 [LIBERO-PRO 固定程序批次](../../configs/examples/libero_programs.yaml)前，填写服务地址、权重摘要和真实开发记录目录。`policy.file` 和 `development_roots` 中的相对路径都以 YAML 所在目录为起点。先跑一题，核对回执后再续跑。修改配置后需换用新的输出目录。

```bash
# 为本批 LIBERO-PRO 任务分配独立的输出目录。
OUT=$(mktemp -d)/can
# 先跑一题，核对观测、动作和回执。
roz eval --config configs/examples/libero_programs.yaml --out "$OUT" --max-cases 1
# 从同一目录继续运行剩余任务。
roz eval --config configs/examples/libero_programs.yaml --out "$OUT" --resume
```

## 冻结什么

- 每例指定唯一 ID、环境、种子和可选的 `source_group`。相同场景换控制器仍视为同一场景。
- 记录解释器、源码、依赖、Skill、配置、策略入口和 `support_files`。变更后另建计划。外部服务和模型版本需要单独核实。
- `development_roots` 声明开发记录。若参考过评测反馈调参，把对应计划列入 `development_evaluations`，另选测试初态。程序只能检查已声明的来源。
- 正式评测关闭任务先验。技能复用对照需单独声明 `task_prior`、`skill_library`、`skill_versions` 及两份入库评测计划。执行时只读冻结副本。

`restricted_program` 执行固定程序。`external_coding_agent` 会启动在线模型。适配器接收 `--run` 和 `--case-json`，只操作现有宿主，结束后由宿主判分。额度不足或无法核实时延后启动。

## 读报告

| 指标 | 算法 |
|---|---|
| 封存覆盖 | 已封存例数 / 计划例数 |
| 原生通过率 | 原生 PASS / 有原生判定的例数，包含异常后已判定的例子 |
| 全计划成功率 | 正常结束且原生 PASS / 计划例数，封存不全或协议未通过时留空 |
| 动作 | `actions_debited` 是预算扣费数，`actions_confirmed` 是已确认数，差额无法核实时 `actions_exact` 留空 |

去掉 `--summary` 可看 JSON。`cases/<id>/run/` 保存程序、观测和事件。报告核对封存摘要。`UNKNOWN`、未执行和原生失败分列。

## 少记一次调用也会低估成本

适配器用 `roz model-call --run RUN --file CALL.json` 上报可见请求、回复、错误、耗时、用量和费用。[字段定义](../../src/roz/records/README.md)。每次重试使用新 `call_id`，同一 ID 只接受内容完全相同的重报。禁止记录凭据。

在线策略必须声明 `model_versions`。未上报的费用留空，已知部分单列。估价见 [pricing.py](../../src/roz/records/pricing.py)。每成功一题的成本包含失败尝试，没有成功时留空。
