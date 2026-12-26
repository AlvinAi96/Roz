# BEHAVIOR 两项抓取子任务

[bridge.py](bridge.py) 使用公共 [inline_png](../../src/roz/runtime/policy/images.py) 无损发送头部、左腕、右腕画面。策略原始回执、实际发送图片和录像采样帧分别计数。

[自动检查](../../src/roz/benchmarks/behavior/checks/README.md)　首次观察前的操作由桥接器拒绝。

[本基准注册与技能](../../src/roz/benchmarks/behavior/README.md) · [信息接入检查](../../docs/information-access.md)

**保持夹持**　单臂位姿规划使用实测关节作为起点。夹爪延续本臂最后下发的目标，只有显式开合才改变目标。复核 `steps.jsonl` 时对照 `arms`、`applied` 与 `observed`。受阻时这三者可以不同。观测和判分不读取指令来推断已经抓牢。

**物理夹爪与判分**　[适配器](single_env.py)使用原生 MultiFingerGripperController 的 smooth 位置模式。两指共用一个以米为单位的位置目标。通用 JointController 和逐指 independent 模式只能报告 UNKNOWN，不能用于本协议。全向底盘使用原生机体系速度接口，限速后积分指令，禁止用仿真坐标补偿位置误差。模型仍读指令里程、关节开度和图像。严禁把裁判的接触信息传给在线栈，严禁改用自动吸附。切换控制器后另开 series，结果分开比较。

**小批复核**　同一版本先跑 `python scripts/behavior/run.py smoke --series trial`，检查空载开合、底盘、双臂和相机。再用 `python scripts/behavior/run.py formal --series trial --max-cases 1` 截取固定顺序的第一项。复核后将上限调为 2，已完成的第一项只读校验。上限表示从计划开头累计的题数，不接受指定正式种子。省略上限会执行整个 50 题计划。用 `report --series trial` 汇总已完成记录。两题各满 25 次才给总成绩。

**性能复核**　固定 harness 的 set_gripper 每次持续 40 步。优先将仿真和规划放在同一张空闲 GPU，并核查启动日志中的实际设备。按 policy-events.jsonl 比较操作耗时与 executed 步数，分开统计初始化和模型等待。重复闭爪前检查实际开度与视觉反馈。本地开发快照不得进入策略。

**扩展入口**　从 [episode.py](episode.py) 的 Policy 进入 [bridge.py](bridge.py) 的 Bridge.handle 和 command。模型首次调用 observe 传空对象，只有内部桥接层解析字符串。开发模式可用 `dev --task picking_up_trash --series mydev` 单跑一个场景。正式模式禁止指定单题。新增底盘或躯干动作时说明坐标系，验证移动后重新测量，并同步本页和 [test_behavior.py](test_behavior.py)。 见[扩展规范](../../docs/extension-guide.md)。

本分支基于 Roz 的 ProductClient 接入 R1 Pro。只测拾取蓝色汽水罐、拾取红色收音机。收音机无需打开。下表为文献的任务成功率，[本地正式成绩](../../artifacts/acceptance/behavior-pickup/README.md) 为 25/25 和 24/25。

| 抓取 | [CaP-Agent0，表 3](https://arxiv.org/html/2603.22435v1) | [ASPIRE，表 7](https://autolab.berkeley.edu/assets/publications/media/2026-11-ASPIRE-Agentic-Skills.pdf#page=22) |
|---|---:|---:|
| 汽水罐 | 72% | 88% |
| 收音机 | 56% | 88% |
| 平均 | 64% | 88% |

每题 25 次，按 2026 公开 train 实例 1–25 交替执行。第 26 号仅开发。宿主在实例加载后记录目标初始高度，同一步夹持指定物体并升高至少 5 mm 即锁定成功。未核实论文使用的场景版本、实例及判分时序完全一致，差值只供参考。这里不统计导航率、完整 BDDL 目标或排行榜成绩。

## 阅读与复核

- run.py 逐回合启动独立进程，禁止并发写入。protocol.py 固定模型、代码摘要、任务和种子。模型为 GPT-6.3 Astra medium，每回合至多 80 次工具调用、6000 步控制、策略时限 1800 秒。
- single_env.py 将 3.9.3 的单场景观测列表、机器人列表和任务对象表适配为单实例，拒绝多个场景。底盘根据已发控制目标推算相对行程，受阻和打滑会造成偏差，需通过相机复核。重置后首步前丢弃六个虚拟关节的初值。按前次里程朝向将连续指令换到机体系，限制平移速度和转速。停驶或执行其他动作时发送零速。手臂只用机器人自身模型规划，不加载障碍地图、场景网格或持物网格。物理夹爪不绑定物体。双臂末端和三台相机的位姿由 URDF、关节编码器与固定安装标定计算。手臂在当前底盘坐标系内规划，虚拟底盘关节归零。用 `ROZ_TEST_BEHAVIOR=1 python -m unittest discover -s tests -p test_behavior_fk.py` 检查虚拟关节变化不会改变测量或速度指令，执行器读取真值时测试直接抛错。旧版 49/50 使用不同的规划及抓取设置，复核旧版请使用提交 38441c0。运动错误单独记录于 motion_errors.jsonl，不向策略传递实体名。episode.py 在进程内将 cuRobo 旧版 wp.torch.device_from_torch 调用转到 Warp 顶层同名函数。
- bridge.py 将单条 JSON 程序转换为观测、像素反投影、导航、躯干或手臂动作。模型只看到三路 RGB、深度测量与本体反馈。未接入外部项目的任务策略。
- episode.py 在宿主侧独立记录判定。每回合保留 policy.json、commands.jsonl、steps.jsonl、witness.json、result.json 和一个三视角 rollout.mp4。仅发布正式回合的三视角合成视频。费用估算依赖逐请求回执，缺项时不填零。
- 启动失败、协议异常、模型中断、证据不完整会阻止继续。保留原目录进行核查。完整回合按摘要复核后跳过，未完成的回合不会自动覆盖。各题满 25 次才计算成功率，两题齐全才计算总差值。

## 独立环境

在本机驱动 595.112.07 下，Isaac Sim 5.1 初始化 RTX 时崩溃，调用栈顶为 librtx.scenedb.plugin.so。保留系统驱动，改用上游适配分支进行兼容性验证。原机环境为 Python 3.12、Isaac Sim 6.2、torch 2.11、NumPy 2.3.1、CUDA 13.0。依赖 [OmniGibson 3.9.3 和 bddl3](https://github.com/StanfordVL/BEHAVIOR-1K/tree/cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def)、[LeRobot 数据接口](https://github.com/wensi-ai/lerobot/tree/bcbfa2e33eba607279ebdf472c4181a2123bed34)、[cuRobo](https://github.com/StanfordVL/curobo/tree/78612f45cef52c3fa0298de243a54cd7ca614414)、[ASPIRE 仿真适配器与判分](https://github.com/NVlabs/ASPIRE/tree/fa00f0ef2bc1d91d594b9aa502c22133c9f538f7)、warp-lang 1.20.1、PyAV 15.1.0、imageio-ffmpeg、Pillow 和已登录的 Codex CLI。先初始化 Warp，再创建 Kit 应用，防止 Replicator 混入 Kit 内置的 Warp 1.17。若用稀疏检出，需保留 docs/assets/OmniGibson_logo.png。依赖源码使用固定提交的独立检出。源码引用不包含数据、密钥或账号。

[环境版本](runtime-versions.txt) 记录本机实际版本，不能当作一条 pip 安装命令。先安装 Isaac Sim 的 all 与 extscache，再安装仿真依赖、PyAV、bddl3 和 cuRobo。用本机 CUDA 13.0 工具链构建 cuRobo。外部 LeRobot 的 src 加入 PYTHONPATH。按上游修复方法隔离独立环境内 Kit 自带的 packaging 及 websockets 副本。依赖检查仍有两项声明冲突，Isaac Sim 指定 cryptography 50.0.1 与 websockets 12–14，OmniGibson 使用 cffi 1.17.1 和 websockets 15 以上。本机使用 cryptography 46.0.0 和 websockets 17.4，两题共 50 个正式回合已运行完成。跨机兼容性尚未验证。

## 复现实验

见[从下载到独立重跑](reproduce/README.md)。使用新入口会创建独立数据盘环境，原机 v5 的两个任务各有 25 个正式回放。离线复核不启动模型和仿真。

```bash
bash scripts/behavior/reproduce/run.sh verify
```
