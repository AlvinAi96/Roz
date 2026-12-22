# BEHAVIOR 两项抓取子任务

本分支基于 Roz 的 ProductClient 接入 R1 Pro。只测拾取蓝色汽水罐、拾取红色收音机。收音机无需打开。下表为文献的任务成功率，[本地正式成绩](../../artifacts/acceptance/behavior-pickup/README.md) 为 25/25 和 24/25。

| 抓取 | [CaP-Agent0，表 3](https://arxiv.org/html/2603.22435v1) | [ASPIRE，表 7](https://autolab.berkeley.edu/assets/publications/media/2026-11-ASPIRE-Agentic-Skills.pdf#page=22) |
|---|---:|---:|
| 汽水罐 | 72% | 88% |
| 收音机 | 56% | 88% |
| 平均 | 64% | 88% |

每题 25 次，按 2026 公开 train 实例 1–25 交替执行。第 26 号仅开发。宿主在实例加载后记录目标初始高度，同一步夹持指定物体并升高至少 5 mm 即锁定成功。未核实论文使用的场景版本、实例及判分时序完全一致，差值只供参考。这里不统计导航率、完整 BDDL 目标或排行榜成绩。

## 阅读与复核

- run.py 逐回合启动独立进程，禁止并发写入。protocol.py 固定模型、代码摘要、任务和种子。模型为 GPT-6.3 Astra medium，每回合至多 80 次工具调用、6000 步控制、策略时限 1800 秒。
- single_env.py 将 3.9.3 的单场景观测列表、机器人列表和任务对象表适配为单实例，拒绝多个场景。上游 3.9.3 的 cuRobo 路径仍调用已删除的 GeomPrim.get_world_scale，宿主按 [3.9.2 的 USD 世界变换分解](https://github.com/StanfordVL/BEHAVIOR-1K/blob/b1979916ec1549b10a4e65e630bc6504a9af1b00/OmniGibson/omnigibson/prims/xform_prim.py#L385-L395) 补回接口。运动错误单独记录于 motion_errors.jsonl，不向策略传递实体名。episode.py 在进程内将 cuRobo 旧版 wp.torch.device_from_torch 调用转到 Warp 顶层同名函数。
- bridge.py 将单条 JSON 程序转换为观测、像素反投影、导航、躯干或手臂动作。模型只看到三路 RGB、深度测量与本体反馈。仿真器内置规划器可使用场景碰撞信息。未接入外部项目的任务策略。
- episode.py 在宿主侧独立记录判定。每回合保留 policy.json、commands.jsonl、steps.jsonl、witness.json、result.json 和一个三视角 rollout.mp4。视频仅本地审阅。费用估算依赖逐请求回执，缺项时不填零。
- 启动失败、协议异常、模型中断、证据不完整会阻止继续。保留原目录进行核查。完整回合按摘要复核后跳过，未完成的回合不会自动覆盖。各题满 25 次才计算成功率，两题齐全才计算总差值。

## 独立环境

在本机驱动 595.112.07 下，Isaac Sim 5.1 初始化 RTX 时崩溃，调用栈顶为 librtx.scenedb.plugin.so。保留系统驱动，改用上游适配分支进行兼容性验证。候选环境为 Python 3.12、Isaac Sim 6.2、torch 2.11、NumPy 2.3.1、CUDA 13.0。依赖 [OmniGibson 3.9.3 和 bddl3](https://github.com/StanfordVL/BEHAVIOR-1K/tree/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def)、[LeRobot 数据接口](https://github.com/wensi-ai/lerobot/tree/bcbfa2e33eba607279ebdf472c4181a2123bed34)、[cuRobo](https://github.com/StanfordVL/curobo/tree/78612f45cef52c3fa0298de243a54cd7ca614414)、[ASPIRE 仿真适配器与判分](https://github.com/NVlabs/ASPIRE/tree/fa00f0ef2bc1d91d594b9aa502c22133c9f538f7)、warp-lang 1.20.1、PyAV 15.1.0、imageio-ffmpeg、Pillow 和已登录的 Codex CLI。先初始化 Warp，再创建 Kit 应用，防止 Replicator 混入 Kit 内置的 Warp 1.17。若用稀疏检出，需保留 docs/assets/OmniGibson_logo.png。依赖源码使用固定提交的独立检出。源码引用不包含数据、密钥或账号。

[环境版本](runtime-versions.txt) 记录本机实际版本，不能当作一条 pip 安装命令。先安装 Isaac Sim 的 all 与 extscache，再安装仿真依赖、PyAV、bddl3 和 cuRobo。用本机 CUDA 13.0 工具链构建 cuRobo。外部 LeRobot 的 src 加入 PYTHONPATH。按上游修复方法隔离独立环境内 Kit 自带的 packaging 及 websockets 副本。依赖检查仍有两项声明冲突，Isaac Sim 指定 cryptography 50.0.1 与 websockets 12–14，OmniGibson 使用 cffi 1.17.1 和 websockets 15 以上。本机使用 cryptography 46.0.0 和 websockets 17.4，空场景已启动。跨机兼容性尚未验证。

在已挂载的非系统盘设置独立根目录 P。将 TMPDIR、HF_HOME、XDG_CACHE_HOME、OMNIGIBSON_APPDATA_PATH、OMNIGIBSON_DATA_PATH 分别设为该根目录下已创建的 tmp、cache/hf、cache、kit、data 目录。设置 OMNIGIBSON_HEADLESS=1 和 OMNIGIBSON_GPU_ID。按官方许可在 OmniGibson 安装 2026 实例、机器人 3.8.2 和场景 3.9.0。安装前比对官方压缩包 SHA-256 与 protocol.ASSETS，校验及安装均成功后在各数据目录的 .verified 中记录实际摘要。

在仓库根目录执行，HARNESS 指向外部适配器仓库，B1K 指向仿真器仓库。正式运行前检查开发日志与视频。

```bash
export PYTHONPATH="$PWD/src:$PWD/scripts:$HARNESS/src:$B1K/OmniGibson:$B1K/bddl3:${PYTHONPATH:-}"
python scripts/behavior/test_behavior.py
python scripts/behavior/run.py plan
python scripts/behavior/run.py check
python scripts/behavior/run.py smoke
python scripts/behavior/run.py dev
python scripts/behavior/run.py formal
python scripts/behavior/run.py report
```

默认结果保存在 P/runs/v1 下，本机使用 --series v5，smoke 为无模型夹爪开合、底盘转向及双臂小幅移动检查，dev 为在线开发，formal 为正式数据。comparison.json 中差值单位为百分点。变更代码后需另设 --series，不可混合不同版本的成绩。
