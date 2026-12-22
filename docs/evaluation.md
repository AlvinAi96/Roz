# 冻结、评测与成本

## 在线评测 Roz C · LIBERO-PRO Astra

先按[首页步骤](../README.md#实际跑-libero-pro-benchmark)使用 `reproduce.py astra`。选择 `--case` 可限定一题，`--single` 控制并发，`--run` 启动实际评测。冻结时核对运行指纹，封存后查看[结果与回放](../README.md#3-看成绩和可视化回放)。只核对已有成绩请看[离线核验](../artifacts/README.md#离线核验)。

## 用自定义配置或固定程序调试

先决定评测对象。固定受限脚本用 `policy.kind: restricted_program`。在线编程策略用 `external_coding_agent`，其适配器会启动模型并可能产生费用。两者各自冻结、独立报告。

[LIBERO-PRO 样例](../configs/libero_pro_eval.yaml) 评测固定程序。先填写本机服务地址、权重摘要和真实开发记录目录，再运行。一次只启动一例可用 `--max-cases 1`。

```sh
roz eval --config configs/libero_pro_eval.yaml --out runs/batches/can --max-cases 1
roz eval --config configs/libero_pro_eval.yaml --out runs/batches/can --resume
```

## 查看结果

```sh
roz evaluate report --plan runs/batches/can/plan.json --summary
```

| 简报 | 分子 / 分母 |
|---|---|
| 封存覆盖 | 已封存用例 / 计划用例 |
| 原生通过（已判定） | 原生 PASS / 有原生 PASS 或 FAIL 的用例，含策略异常退出后由宿主封存的原生判定 |
| 全计划成功率 | 执行正常结束且原生 PASS 的用例 / 全部计划用例，封存齐全且协议通过后显示 |

简报只读取封存。去掉 `--summary` 可获取 JSON，按用例打开 `cases/<id>/run/` 查看程序和观测。调度设置见[评测模块](../src/roz/eval/README.md)。

启用 Codex 额度预检时，具备五小时和周额度的账户分别核对两个门槛。服务商确认只有周窗口的 Pro 方案只核对周额度；方案或窗口无法确认时延后启动。预检只读取现有额度。见 [OpenAI 额度说明](https://help.openai.com/en/articles/20001516-managing-usage-with-gpt-6-astra-in-work-and-codex)。

## 分开冻结和执行

`--phase evaluation` 在单次运行中限制恢复和经验回写。需要固定版本、用例和费用时使用批次入口。下面的例子只用轻量环境，无需下载权重。

```sh
roz evaluate freeze --spec examples/evaluation-tabletop.json --out runs/fixture-eval-001
roz evaluate verify --plan runs/fixture-eval-001/plan.json
roz evaluate run --plan runs/fixture-eval-001/plan.json
roz evaluate report --plan runs/fixture-eval-001/plan.json --summary
roz report --run runs/fixture-eval-001/cases/fixture101/run
```

表格示例仅测试执行协议。原生 Panda 示例使用 `examples/evaluation-panda.json`，
需在安装 Robosuite 的同一个解释器中冻结和执行。每个输出目录只允许执行一次；
再次实验必须声明新计划。冻结之后修改源码、技能或依赖需要重新冻结。

计划保存 Python/解释器哈希、Roz 源文件、项目技能、许可证/配置哈希、已安装
包版本，以及原生后端 NumPy/MuJoCo/Robosuite 包树摘要。策略入口与显式
`support_files` 被复制并校验；其余依赖用环境中的版本，外部资源/服务端权重
不能靠本地摘要固定。渲染/资源环境按计划传入子进程。包版本清单不是所有第三方
包的内容证明，模型版本名也是调用者声明，未获得服务商证明。

`cases` 必须列出唯一 id、backend、非负 seed，可加 `source_group`；不接受在
执行中随机抽取用例。同一 Panda Lift 场景的 OSC/关节控制器共用场景键，换
控制器不能避开重叠检查。冻结和每次执行前后重新检查声明的 `development_roots`
中的开发记录及选中经验来源，拒绝场景键或分组重叠、开发元信息被移除/修改。
经验库按相关后端复制、固定文档及证据；不指定库就使用空快照。

### 冻结指定技能版本

做技能复用对照时，可显式开启 `information_access.task_prior`，填写技能库和完整版本号。将各版本的两份入库清单列入 `development_evaluations`，并在开发来源中包含这些清单引用的原开发记录。路径相对批次配置文件。

```yaml
information_access: {task_prior: true, privileged: false, trusted_code: false}
skill_library: ../skills
skill_versions: [observed-vla-basket-transfer@1.0.0]
development_evaluations:
  - /实际入库基线/plan.json
  - /实际入库候选/plan.json
```

冻结时核对两份入库证据、技能正文和测试初态划分。执行时 `search_experience` 从批次的只读副本返回匹配版本。原技能库可继续开发，已冻结版本的摘要须保持一致。默认评测继续关闭任务先验。

划分检查只覆盖声明目录和经验来源，无法发现未记录的人工调参/外部数据。不同
seed 只是初始布局划分，不证明任务、物体或机器人泛化。曾在评测结果上修改策略
后，该用例也应纳入开发来源，另选测试集；系统不能自动证明外部策略未见过数据。

默认策略的上下文和工具回执只提供仿真环境类型、任务原句、硬件接口与获准的观测。
套件、任务号和官方初态索引留在宿主及回放记录中，用于复现和报告。

每例在独立宿主进程执行，计时从监督器开始准备该例起，覆盖版本复查、仿真初始化、
策略及最终检查。截止时终止已发现的所属进程树（包括另开 session 的子进程），
避免原生调用卡死阻塞整批；这是可信代码的 Linux 看护，**不是安全沙箱**。
策略适配器接收 `--run RUN --case-json FILE`，操作已有宿主，不得另建运行或直接
改内部状态。正常退出后由宿主独立检查最终任务。执行错误和超时保留在全部计划
用例的分母中。执行 completed 且任务 PASS 才计成功。协议漂移时状态为 FAIL，
只有封存缺失时为 NOT_CHECKED，两者都使全计划成功率为 null。任务状态未知时不计成功。

`result.json`、策略日志、片段源码/结果、观测和事件按例封存哈希，报告会校验证据。
哈希用于发现意外修改，不提供对有权重写全部文件的攻击者的不可抵赖证明。
本机会话地址 `run/host.json` 不进入证据索引，也不能通过网页下载。

动作分开报告：`actions_debited` 是保守预算扣除；`actions_confirmed` 是后端返回
成功的控制调用；中断中无法确认的调用差额保留为未知，此时 `actions_exact=null`。
进度文件在每次调用前后更新；硬杀无法补写的原生状态不会被推断为已完成。
开发成本仅统计冻结时声明目录中能读到的记录，是下界，不包含未记录的工程工作。
评测总时间与每成功任务成本包含失败例；没有成功例时比值为 null。

## 模型输入输出和费用

适配器可用 `roz model-call --run RUN --file CALL.json`，或 `command(RUN,
{'command':'model-call','call':...})` 报告每次终态调用。生成片段也可使用
`record_model_call(...)`。每次实际请求/重试使用不同 `call_id`；同 id 同内容幂等，
同 id 不同内容拒绝。错误调用同样记录并计费，不记录隐藏思维链。

```json
{
  "call_id": "request-001",
  "provider": "your-provider",
  "model": "exact-version-id",
  "request": {"messages": [{"role": "user", "content": "visible prompt"}]},
  "response": {"text": "visible answer"},
  "error": null,
  "usage": {"input_tokens": 120, "output_tokens": 40, "cached_input_tokens": null},
  "cost_usd": null,
  "elapsed_s": 1.2
}
```

不要把凭据放进记录。结构化的常见凭据键会脱敏；自由文本中的秘密无法可靠识别。
记录是调用者报告，宿主不能发现未上报请求、证明用量或收费。`model_usage` 为
`not_used/reported/unavailable`；外部 Coding Agent 必须声明 `model_versions`，
不能声明 not_used，记录的版本与声明不同会使协议失败。费用未知保留 null；
已知部分另列 known_sum。只有明确未使用模型且没有调用记录时总模型费可记 0。
调试页显示动作确认数、模型记录链接、token 和已报告费用；离线查看无需加载模拟器。

## 评测反馈用于开发

调整策略时，如果参考过旧评测反馈，在下一份 spec 的 `development_evaluations`
列出旧 `plan.json` 路径。系统核验其封存证据，把所有计划场景纳入下一次开发划分，
并保留能读取的失败、程序、动作和耗时成本。原运行仍保持 evaluation，不修改
原始 phase，也不绕过“评测不能把自身经验回写”的限制。后续测试必须另选场景。
该声明仍不能自动发现未申报的人工调参；缺失终态/费用的成本继续标记未知或下界。
