# 冻结、评测与成本

四套基准的运行入口见[脚本](../../scripts/README.md)，成绩和复现条件见[实验](../benchmarks/README.md)。文中 `roz evaluate` 命令只演示单臂批次流程。

## 改完策略怎么测

1. 先做[信息检查](../development/information-access.md)。用封存记录定位失败，区分动作没完成、指令有歧义和判据额外要求。后两类留录像复核，不据此改策略。
2. 先测退步明显的基准。当前优先 RoboTwin、RoboDojo，再看 LIBERO-PRO，最后跑 BEHAVIOR。资源充足时可并行。修改移动底盘或夹爪时，在全测前先运行 [R1 Pro 专项测试](../../tests/native/README.md)。
3. 先用[检查点](../../src/roz/runtime/checkpoint/README.md)验证修改，再用未参与调试的初态小批配对。保持模型、预算和观测权限一致，记录成功率、完整耗时和 Token。全测前冻结版本，开发结果不计入成绩。

计划参加 RoboDojo 官方评测时，遵守 [Agent Track 规则](https://robodojo-benchmark.com/leaderboard/agent-rule)。本地布局的回放也不得用于调参、选择方案或迭代参赛代码。

## 本地走一遍

用轻量场景验证冻结、执行、封存和报告。无需模型或权重。`runs` 是样例声明的开发记录目录。

```bash
mkdir -p runs
OUT=$(mktemp -d)/tabletop
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
roz evaluate verify --plan "$OUT/plan.json"
roz evaluate run --plan "$OUT/plan.json"
roz evaluate report --plan "$OUT/plan.json" --summary
roz report --run "$OUT/cases/fixture101/run"
```

预期两例均为 `completed`，各走一步后终局为 `FAIL`。示例只检查动作、封存和统计。遇到 `policy_error` 先查用例目录中的 `policy-stderr.txt`。

运行 [LIBERO-PRO 固定程序批次](../../configs/examples/libero_programs.yaml)前，填写服务地址、权重摘要和真实开发记录目录。`policy.file` 和 `development_roots` 中的相对路径都以 YAML 所在目录为起点。先跑一题，核对回执后再续跑。修改配置后需换用新的输出目录。

```bash
OUT=$(mktemp -d)/can
roz eval --config configs/examples/libero_programs.yaml --out "$OUT" --max-cases 1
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
