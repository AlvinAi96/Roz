# BEHAVIOR 两项移动抓取实验

2026-12-23，Roz 使用 GPT-6.3 Astra medium，在 R1 Pro 上完成两题各 25 个公开实例。**49/50 成功，平均任务成功率 98%**。两题等权，差值为百分点。

| 子目标 | Roz 本地 | CaP-Agent0 | ASPIRE | 相对 CaP-Agent0 | 相对 ASPIRE |
|---|---:|---:|---:|---:|---:|
| 从地面拾取蓝色汽水罐 | 25/25 · 100% | 72% | 88% | +28 | +12 |
| 从桌面拾取红色收音机 | 24/25 · 96% | 56% | 88% | +40 | +8 |
| 平均 | 49/50 · 98% | 64% | 88% | +34 | +10 |

对照取 [CaP-X 表 3](https://arxiv.org/html/2603.22435v1) 和 [ASPIRE 表 7，第 22 页](https://autolab.berkeley.edu/assets/publications/media/2026-11-ASPIRE-Agentic-Skills.pdf#page=22) 的 Task 列。ASPIRE 使用 Opus 4.6 和开发种子 26–35 上积累的技能。本地只使用第 26 号开发实例检查接口，正式使用两题各自的 1–25 号实例，不重复选择结果。模型、版本和开发方式有差异，未逐个验证与原论文初始场景完全一致。这里是两项抓取的跨论文数值对照，不能据此推断完整 BEHAVIOR 排名。

## 判定与失败

使用外部 ASPIRE 仓库提供的环境适配器、规划器与抓取判据。策略通过 Roz 的独立 ProductClient 会话读取三路 RGB、深度测量和本体反馈，分段下发 JSON 动作。宿主在每个控制步独立检查，夹住指定物体且相对实例加载后的基准高度抬升至少 5 毫米即锁定成功。无需打开收音机，不计算导航成功率。判定不发送给策略。框架使用辅助抓取和仿真场景碰撞规划，结果不代表真机能力。

唯一失败是收音机 14 号。底盘导航终止，控制器报告目标位置下方没有地面支撑。该回合执行 629 步，目标未被夹持，最大抬升为零。按失败计入，未重跑。其余 49 个回合的最大抬升均超过 14 厘米。

## 可复核材料

- [执行计划与源码摘要](plan.json) · [逐回合审计表](audit.csv) · [汇总](comparison.json) · [评测程序](../../../scripts/behavior/README.md)
- 运行提交 a1110fe。2026-12-23 00:58 至 07:17（北京时间），正式批次墙钟时间约 6 小时 19 分钟，不含安装和开发检查。累计 39,281 个控制步。推理和仿真逐回合串行，仿真主卡为 GPU 0。
- 复核覆盖 50 个单独的模型会话、重置实例、控制步序列、抓取证据、文件摘要和视频解码。50 个视频的 SHA-256 互不重复。每段视频合并头部与双腕视角，保留失败回合。仓库不携带场景、密钥、账号或完整运行目录。

## 无需 GPU 的复核

[打开离线回放页](replay/index.html) · [唯一失败录像](replay/turning_on_radio-14/rollout.mp4) · [复现指南](../../../scripts/behavior/reproduce/README.md)

下载分支后在本地浏览器打开回放页。在仓库根目录执行下列命令可重算结果并检查文件一致性。

```bash
python3 -B artifacts/acceptance/behavior-pickup/verify.py
```

每个正式回合包含原始 MP4、重置元数据、动作程序、压缩的控制步、抓取判定和结果摘要。steps.jsonl.gz 按解压后的原始字节核验。完整 policy.json 含会话标识，留在原机，仅保留其摘要。audit.csv 中的调用数由原机模型记录统计。离线检查覆盖已发布文件，完整模型回执及视频解码由原机 review.py 核查。

仅收录本次实验生成的研究回放，按 [BEHAVIOR 数据许可](https://github.com/StanfordVL/BEHAVIOR-1K/blob/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def/OmniGibson/omnigibson/utils/asset_utils.py#L483-L495) 使用。请勿提取或转发场景资源与密钥。

## 逐回合视频

点击结果打开对应 MP4。GitHub 未提供预览时可下载播放。

| 实例 | 蓝色汽水罐 | 红色收音机 |
|---:|---|---|
| 1 | [成功 · 1067 步](replay/picking_up_trash-01/rollout.mp4) | [成功 · 470 步](replay/turning_on_radio-01/rollout.mp4) |
| 2 | [成功 · 562 步](replay/picking_up_trash-02/rollout.mp4) | [成功 · 723 步](replay/turning_on_radio-02/rollout.mp4) |
| 3 | [成功 · 1125 步](replay/picking_up_trash-03/rollout.mp4) | [成功 · 432 步](replay/turning_on_radio-03/rollout.mp4) |
| 4 | [成功 · 1479 步](replay/picking_up_trash-04/rollout.mp4) | [成功 · 791 步](replay/turning_on_radio-04/rollout.mp4) |
| 5 | [成功 · 813 步](replay/picking_up_trash-05/rollout.mp4) | [成功 · 558 步](replay/turning_on_radio-05/rollout.mp4) |
| 6 | [成功 · 545 步](replay/picking_up_trash-06/rollout.mp4) | [成功 · 766 步](replay/turning_on_radio-06/rollout.mp4) |
| 7 | [成功 · 977 步](replay/picking_up_trash-07/rollout.mp4) | [成功 · 452 步](replay/turning_on_radio-07/rollout.mp4) |
| 8 | [成功 · 961 步](replay/picking_up_trash-08/rollout.mp4) | [成功 · 410 步](replay/turning_on_radio-08/rollout.mp4) |
| 9 | [成功 · 1045 步](replay/picking_up_trash-09/rollout.mp4) | [成功 · 428 步](replay/turning_on_radio-09/rollout.mp4) |
| 10 | [成功 · 985 步](replay/picking_up_trash-10/rollout.mp4) | [成功 · 560 步](replay/turning_on_radio-10/rollout.mp4) |
| 11 | [成功 · 369 步](replay/picking_up_trash-11/rollout.mp4) | [成功 · 796 步](replay/turning_on_radio-11/rollout.mp4) |
| 12 | [成功 · 922 步](replay/picking_up_trash-12/rollout.mp4) | [成功 · 575 步](replay/turning_on_radio-12/rollout.mp4) |
| 13 | [成功 · 618 步](replay/picking_up_trash-13/rollout.mp4) | [成功 · 725 步](replay/turning_on_radio-13/rollout.mp4) |
| 14 | [成功 · 1309 步](replay/picking_up_trash-14/rollout.mp4) | [失败 · 629 步](replay/turning_on_radio-14/rollout.mp4) |
| 15 | [成功 · 786 步](replay/picking_up_trash-15/rollout.mp4) | [成功 · 411 步](replay/turning_on_radio-15/rollout.mp4) |
| 16 | [成功 · 579 步](replay/picking_up_trash-16/rollout.mp4) | [成功 · 776 步](replay/turning_on_radio-16/rollout.mp4) |
| 17 | [成功 · 996 步](replay/picking_up_trash-17/rollout.mp4) | [成功 · 645 步](replay/turning_on_radio-17/rollout.mp4) |
| 18 | [成功 · 428 步](replay/picking_up_trash-18/rollout.mp4) | [成功 · 277 步](replay/turning_on_radio-18/rollout.mp4) |
| 19 | [成功 · 950 步](replay/picking_up_trash-19/rollout.mp4) | [成功 · 861 步](replay/turning_on_radio-19/rollout.mp4) |
| 20 | [成功 · 1278 步](replay/picking_up_trash-20/rollout.mp4) | [成功 · 623 步](replay/turning_on_radio-20/rollout.mp4) |
| 21 | [成功 · 672 步](replay/picking_up_trash-21/rollout.mp4) | [成功 · 533 步](replay/turning_on_radio-21/rollout.mp4) |
| 22 | [成功 · 1285 步](replay/picking_up_trash-22/rollout.mp4) | [成功 · 1162 步](replay/turning_on_radio-22/rollout.mp4) |
| 23 | [成功 · 1271 步](replay/picking_up_trash-23/rollout.mp4) | [成功 · 505 步](replay/turning_on_radio-23/rollout.mp4) |
| 24 | [成功 · 861 步](replay/picking_up_trash-24/rollout.mp4) | [成功 · 671 步](replay/turning_on_radio-24/rollout.mp4) |
| 25 | [成功 · 1575 步](replay/picking_up_trash-25/rollout.mp4) | [成功 · 1044 步](replay/turning_on_radio-25/rollout.mp4) |
