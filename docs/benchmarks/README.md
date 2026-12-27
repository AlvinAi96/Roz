# 四套仿真评测

## 模块职责

这里记录 Roz 用哪些任务评测、怎样判断成功、怎样复现。点击基准名可查官方协议、每题指令、初态和本地差异。

## 评测计划

| 基准 | 机器人 | 本次范围 | 初态选择 |
|---|---|---|---|
| [LIBERO-PRO](libero.md) | Panda 单臂 | 4 组共 40 题 | 每题 1 个固定初态 |
| [RoboTwin](robotwin.md) | Aloha-AgileX 双臂 | Clean 50 题 | 从种子 2 开始 |
| [RoboDojo](robodojo.md) | ARX X5 双臂 | Agent Track 34 题 | 种子 0，布局 0 |
| [BEHAVIOR](behavior.md) | R1 Pro 移动双臂 | 2 个抓取子目标 | 每项实例 1–5 |

合计 **134 个回合**。四套基准的任务难度和计分单位不同，分别报告。与官方协议不同的成绩仅供参考。RoboDojo 开发中用过本地布局的试跑反馈，详见[参榜限制](robodojo.md#评测方法)。

## 共同设置

- 固定提交 [d1d4120](https://github.com/AlvinAi96/Roz/commit/d1d41206aed76b02aab9bd4e5d56b907243ef810)。[GPT-6.3 Astra](../../configs/policy.json) 使用 `medium` 推理强度，评测会话不请求 Fast。模型可直接调用工具或提交受限程序。
- [评测机](../../README.md)配备四张 24 GB RTX 4090。每套一次执行一题，各套按实际硬件余量并行。
- 模型只使用任务指令、获准的传感器、标定和本轮执行反馈。宿主单独评分。[信息边界](../development/information-access.md)
- 保留有效失败。无有效终局的中断才允许从原初态补测，首轮和补测分开统计。人工复核不改变原生判定。
- 完整耗时从外层预检放行计到评测进程退出，含启动和在线等待。不计另行生成回放的用时。Token 包括缓存命中的输入和全部输出。

## 导出本次清单

标准清单有 174 个回合。本轮在 BEHAVIOR 第 5 回合后缩小范围，按原顺序取前 10 回合，保留已跑的 5 回合。其余三套全跑。在仓库根目录执行下列命令，无需启动仿真或调用模型。

```bash
PYTHONPATH=src python - <<'PY' > plan.json
import json
from scripts.benchmarks import inventory

plan = inventory()
plan["behavior"] = plan["behavior"][:10]
assert sum(map(len, plan.values())) == 134
print(json.dumps(plan, ensure_ascii=False, indent=2))
PY
sha256sum plan.json
```

清单 SHA-256 为 `b3be29ce036509fa267f21ac7358baf76388ae50bcaece7ae4f4bfcc99f0cff2`。执行时仍需按各套说明启动，BEHAVIOR 使用 `formal --max-cases 10`。

[安装与运行](../../scripts/README.md) · [如何添加基准](../development/extension-guide.md)

每套先验证第一题，再按清单顺序扩展。代码、配置或技能变更后重新验收，旧回合单独封存。整套核验后发布成绩。录像与复现包保存在私人空间，通过基准名和视频编号查找。
