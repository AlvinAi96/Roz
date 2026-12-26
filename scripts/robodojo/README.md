# RoboDojo 34 题复现实验

[混合策略](../../docs/policy-standard.md)　模型首次调用 observe。变更执行层、适配器或操作说明后，复查 sensor_policy.json 与 run.py 的校验范围，执行 `python scripts/robodojo/run.py check`。

逐请求估价复用[公共计价脚本](../astra_cost.py)，与当前策略一起核对摘要。只在用量完整时汇总美元等效成本。修改像素测量时核对每组两个视角、每批 1 到 12 组的约束，Skill 中只给参数格式，具体像素来自本轮观测。

[自动检查](../../src/roz/benchmarks/robodojo/checks/README.md)　单次启动时核对种子和布局。

**扩展入口**　模型接口与执行路径见[双臂控制程序](joint/README.md)。改动 program 字段时同步子目录的示例和本页受影响的部署、验证步骤。 见[扩展规范](../../docs/extension-guide.md)。

当前 bench.patch 移除了共享 cuRobo 规划器的固定桌面碰撞体。保留机器人自碰撞检查。提示词不含固定桌高或抓取高度，像素定位只接受两台相机的对应点。宿主根据 URDF、关节编码器和安装标定计算末端与相机位姿。动作期间只按步数限制停止，模型结束后由原生裁判结算。所有任务都使用同一规划入口，因此使用新目录重跑 34 题。旧归档的分数与视频对应旧版补丁，复核旧版请使用提交 38441c0。

在解压目录或 Roz 根目录执行以下命令。只涉及仿真。先核对已有结果，再按需要运行新实验。

## 1. 无 GPU 复核

```bash
python3 -B scripts/robodojo/run.py check
```

需要 Linux、Python 3.12 和 coreutils。预期输出为 30/34（88.24%），逐题平均分 90.00，34 个合成视频。脚本校验[报告和视频](../../artifacts/acceptance/robodojo-34/README.md)和指令。当前策略、配置、公共检查、运动学模块、守卫、策略服务、中断诊断和宿主启动脚本按 sensor_policy.json 独立核验。独立分享包另附 evidence，逐题核对原始判分、执行记录摘要与步数。复核不会启动模型。打开[回放页](../../artifacts/acceptance/robodojo-34/index.html)即可观看每题一份的三视角合成录像。

## 2. 准备新实验

原机为 Linux x86_64、RTX 4090、驱动 595.112.07、Python 3.12.3、Isaac Sim 6.0.0.1。使用兼容的 NVIDIA GPU 和驱动，准备 Git、GNU patch、taskset、uv、hf 和足够的磁盘空间。下列 Bash 示例假设在同一终端操作，选择全新的本地目录，支持软链接。仅数据就有 41.31 GB，另需仿真依赖、缓存及录像空间。先阅读并遵守上游项目、数据集和 NVIDIA 软件许可。

```bash
BASE="$HOME/roz34-local"
mkdir -p "$BASE"
export DOJO="$BASE/RoboDojo" ASSETS="$BASE/data/Assets" WORK="$BASE/trial-01"
export SIM_PY="$BASE/sim/bin/python"
# 物理 GPU 编号须与渲染设备一致。进程内使用映射后的 cuda:0。
export CUDA_VISIBLE_DEVICES=0 ROZ_RENDER_GPU=0
PY="$BASE/protocol/bin/python"
RUN=scripts/robodojo/run.py
git clone https://github.com/RoboDojo-Benchmark/RoboDojo.git "$DOJO"
git -C "$DOJO" checkout --detach d419d611ff7c5541be986c43e63420fa70e792c8
git -C "$DOJO" submodule update --init
hf download RoboDojo-Benchmark/RoboDojo --repo-type dataset \
  --revision 7289160159f99f9a65d3dc56921b053e14676326 --include 'Assets/*' --local-dir "$BASE/data"
python3 -B "$RUN" assets
uv venv --python 3.12.3 "$BASE/protocol"
uv venv --python 3.12.3 "$BASE/sim"
uv pip install --python "$PY" --no-deps -r scripts/robodojo/protocol.txt
uv pip install --python "$SIM_PY" --no-deps --extra-index-url https://pypi.nvidia.com \
  -r scripts/robodojo/sim.txt
uv pip check --python "$SIM_PY"
"$PY" -B "$RUN" prepare
```

assets 读取 15,018 份资产，按 Git blob 和 LFS 摘要校验。两个 txt 是实测环境的包版本清单，未包含二进制、轮子摘要或账号。安装示例未在全新机器验收。遇到依赖缺失应先核对平台、软件源与锁定版本。prepare 检查 Python 3.12、两个环境合计 221 个包版本、 [四个 Git 版本](revisions.json)、布局和复制后的 1,352 份文件，在 WORK 中应用补丁，不改上游源码。保持解压目录和依赖路径不变。

## 3. 先自检，再按需付费运行

阅读并自行接受 Isaac Sim EULA 后方可在当前终端设置 `export OMNI_KIT_ACCEPT_EULA=YES`。默认设备为 GPU 0，CPU 为 0–15，可通过 ROZ_CPUS 指定允许的 CPU 列表。冷启动可能需要几分钟。

```bash
"$PY" -B "$RUN" smoke
```

smoke 使用 34 题之外的 align_blocks，仅观测和等待 4 步，不调用模型，不计分。检查 WORK/runs/align_blocks 下的日志及 WORK/eval_result 下的录像。

正式实验需要接收者自己的 Codex CLI 登录、内置 OpenAI 提供方以及 gpt-6.3-astra 的 medium 权限。打包时本机 CLI 为 0.175.0。正式运行会向模型服务发送指令和图像并产生用量。原有效轮次合计约 6 小时 38 分钟，等效估算 65.38 美元，未含中断及预检，实际计费请自行确认。

```bash
"$PY" -B "$RUN" run --task 1
"$PY" -B "$RUN" run --all
"$PY" -B "$RUN" summary
```

单题编号 1–34。全量命令按顺序执行，已核验题目会复核后跳过。每个 WORK 只允许一个执行进程。保留已启动但未完成的目录并停止，不自动补跑。查阅 runs/任务名 下的 host.log、policy.log、interrupted.json。需要重新实验时另设全新 WORK，从 prepare 开始，单独报告中断与重试。不要对外分发原始工作目录。

summary 检查每题模型回执、动作与执行步、折衣物接触缓冲区、仿真端的三路原始视频解码、原生 layout 和终局结果。缺题时不报整套成功率。逐题 verified.json 的 score 为 0–1，报告按百分制。执行记录见 execution.jsonl，原生结果见 eval_result 下的 _result.json。

## 4. 实验边界与代码入口

- [官方任务顺序](https://robodojo-benchmark.com/leaderboard/detail-description)排除 Open。原实验在观察开发轨迹后优化，按题等权，每题各取 seed 0、layout 0 的一个有效轮次。第 25、28 题有服务中断和补测，详见报告。单布局不能估计跨布局稳定性，也不代表官方榜单成绩。
- [调度](run.py)调用 [策略服务](server.py) 和 [仿真宿主](host.sh)。[策略](joint/planner.py)每题新建会话，只接收当前指令、三路 RGB、机器人反馈、相机测量及剩余步数。[执行桥](joint/deploy.py)每段至多 20 步。[守卫](guard.py)拒绝额外布局和替补种子。
- 冻结实际评测的 joint 源码。通用启动器由原批次脚本整理，移除机器绝对路径。RoboDojo 和 IsaacLab 补丁覆盖 9 和 15 个文件，涉及 Isaac Sim 6 API、流体、折衣物复位、关节规划配置、请求超时和宿主退出。cuRobo 模板运行时填入资产路径。官方 5.1 环境与这里的物理行为可能不同。
- 模型服务版本、采样和 GPU 物理计算可能变化。跨机对比应同时报告逐题差异、失败及中断，不能保证再次得到相同动作或分数。第三方源码、数据和依赖适用各自许可。

## 5. 直接启动与中断复核

单题和批量运行在本地校验通过后直接启动正式任务。没有独立的模型预检或预检退避等待。模型请求在正式回合中发起，出错时保留该回合记录。

等待动作 360 秒、等待观测 180 秒、模型会话 1800 秒的上限不变。动作或观测超时会通知客户端停止等待。宿主异常退出时服务唤醒等待中的策略，正常终局仍允许封存。新版兼容补丁保留 SIGTERM 的正常关闭路径，不再把 SIGSEGV 和 SIGABRT 引入 Python 关闭回调。宿主启用 faulthandler 以尽量记录故障现场。旧目录校验值不同，不能原地替换补丁。

只读复核中断可执行 `python scripts/robodojo/incident.py "$WORK/runs/任务名"`。先看宿主退出码，再看动作、观测超时和模型回执。旧日志保留文本兼容。新回执按 DEADLINE_REACHED 和 STREAM_LOST 区分模型时限与终态前断开。断流次数只作诊断。未能归因时保留 unclassified，所有中断均不产生有效成绩。新记录写入 interrupted.json。离线回归用 `PYTHONPATH=src python -m unittest discover -s tests -p test_robodojo_interruptions.py -v`。

## 6. 相机同步和渲染耗时

[host.sh](host.sh) 只对当前 Isaac Sim 子进程设置 `--/UJITSO/enabled=false`，避开 RTX Hydra 几何流式加载计算显存预算时的同步等待。其影响还包括 UJITSO 材质、纹理和 PhysX 烹饪服务。启动日志会报告 `resources.dataStoreConfigurator is false` 与 UJITSO Cooking Compute Service 不可用。保留这些日志，不能据此认定其他资产和旧版本等价。未修改已安装的 Kit、原始仿真仓库或资产。

[base.py](joint/base.py) 中的 `verify_capture` 在进入回合、每次取图前核验实际配置。几何流式加载必须关闭，Hydra 材质、材质数据库、USD、渲染器与 Hydra 帧同步必须保持开启。字段缺失或值不符即报错，中断按第 5 节记录。需要新 WORK，不能将旧回合的宿主脚本或策略替换后继续。

[deploy.py](joint/deploy.py) 同步等待一次动作请求，等待期间不渲染。首次观测和实际执行动作后获取三路新图，零步沿用原观测。保留原生相机交付检查。host.log 的 `ROZ_CAPTURE` 记录配置已核验，`ROZ_GET_OBS` 记录已执行段数和取图秒数。旧版 `ROZ_IDLE` 只用于历史对照，不与模型等待相加。

离线测试可运行 `PYTHONPATH=src python -m unittest discover -s tests -p 'test_robodojo*.py' -v`。原生对照需固定种子、动作和等待序列，核对每段执行反馈、步数、全部相机输出与长尾耗时。来源分支的对照只覆盖 push_T 固定轨迹。融合后的原生表现尚未验证。其他任务尤其涉及不同碰撞几何的场景，需要单独对照。新版运行应与历史协议分开报告。
