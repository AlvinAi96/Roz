# 运行示例

## 模块职责

用可运行的小任务演示如何发指令、取得反馈和查看结果。

从仓库根目录执行，先按[首页](../README.md)安装 Roz。[本地练习配置](../configs/README.md#本地练习)放在 `configs/examples/`，本目录存放示例程序和 Notebook。示例只供开发验证，和正式评测分开。

## 1. 先跑一步

[打开 Notebook](quickstart.ipynb)，选择安装了 Roz 的 Python 内核，依次运行四个代码单元。预期两条记录均为 `completed 1 FAIL`。

也可以用命令行逐步操作。本例中的 `roz run` 会在前台持续运行，等待操作指令，因此建议打开两个终端。请在两个终端中分别进入 Roz 仓库根目录，执行 `source .venv/bin/activate` 激活同一个虚拟环境。

- **终端 A** 启动并维持桌面仿真会话。
- **终端 B** 连接该会话，获取观测、执行程序并查看结果。

**运行目录**　Roz 会自动创建 `--run` 指定的目录（本例为 `runs/first`），用于保存会话信息和执行记录。同一次试跑中，两个终端的 `--run` 必须指向同一个目录。

**再次试跑**　Roz 会拒绝覆盖已有的运行记录。请留在仓库根目录，把终端 A 和 B 所有命令中的 `runs/first` 统一换成新路径，例如 `runs/second`。

**终端 A · 启动仿真会话**

```bash
# 启动桌面会话，在 runs/first 中保存本次操作记录。
roz run --config configs/examples/tabletop.yaml --run runs/first
```

等终端 A 输出 `session`、`url` 和 `run` 等会话信息后，保持它运行，切换到终端 B。

**终端 B · 执行任务并查看结果**

```bash
# 读取执行前的观测，确认当前步数。
roz observe --run runs/first

# 让机器人移动一步，返回移动前后的步数。
roz exec examples/first_step.py --run runs/first

# 结束会话并封存记录，终端 A 中的 roz run 随之退出。
roz finish --run runs/first

# 查看程序执行结果和任务判定。
roz report --run runs/first

# 自动选择空闲端口，启动本次会话的回放页。
roz view --run runs/first --port 0
```

在浏览器中打开终端 B 输出的 `viewer` 地址。查看完毕后，在终端 B 按 `Ctrl+C` 停止回放服务。

[first_step.py](first_step.py) 从 0 步走到 1 步。程序返回 `PASS`，抓取目标未完成，任务返回 `FAIL`。要同时核对两个初态，使用 [evaluation-tabletop.json](evaluation-tabletop.json)。

```bash
# 创建开发记录目录，供下一步检查初态是否重复。
mkdir -p runs
# 在新建的临时目录下指定本批次的输出路径。
OUT=$(mktemp -d)/batch

# 将两个桌面初态、示例程序和执行预算固定到评测计划中。
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
# 在 CPU 上按计划执行两个单步用例。
roz evaluate run --plan "$OUT/plan.json"
# 分别查看两个用例的执行状态和任务判定。
roz evaluate report --plan "$OUT/plan.json" --summary
```

## 2. 测试独立模块

[learned_probe.py](learned_probe.py) 用合成样本训练小控制器，检查闭环执行。只需 CPU。

```bash
# 安装训练小型控制器所需的可选依赖。
python -m pip install -e '.[learning]'

# 用合成样本训练控制器，并在桌面环境中验证闭环执行。
python examples/learned_probe.py --backend tabletop --run runs/controller
```

[sensor_state_probe.py](sensor_state_probe.py) 在原生仿真里核对抓取或释放后的视觉估计。按[安装说明](../docs/guides/installation.md)配置 Robosuite 和渲染器。

```bash
# 抓起红色方块，检查视觉估计能否识别方块随夹爪移动。
python examples/sensor_state_probe.py runs/held held

# 松开夹爪后再次测量，检查视觉估计能否识别方块已释放。
python examples/sensor_state_probe.py runs/drop drop
```

## 3. 测试单臂控制

以下两段由 `roz exec` 执行。先安装 LIBERO-PRO 和[外部服务](../docs/guides/installation.md)，填入对应的 socket 绝对路径。会话结束后用 `roz report --run 目录` 核对动作数。

**[抓罐入篮](can_to_basket.py)** 需要 SAM 3 和 PyRoki。在[手动配置](../configs/examples/libero_manual.yaml)填好地址。

```bash
# 在终端 A 启动 LIBERO-PRO 手动会话并保持运行。
roz run --config configs/examples/libero_manual.yaml --run runs/can

# 在终端 B 提交抓取罐子并放入篮子的程序。
roz exec examples/can_to_basket.py --run runs/can
# 在终端 B 结束会话并封存这次抓放的记录。
roz finish --run runs/can
```

**[单卡联调](libero_single_gpu.py)** 需要在同一张卡上运行 SAM 3、VLA 和仿真。把以下内容保存为 `runs/vla.yaml`，用本机服务地址替换示例路径。

```yaml
backend: libero-swap-can
agent: manual
seed: 0
sensors: rgbd
sam3_socket: /tmp/roz/sam3.sock
vla_socket: /tmp/roz/vla.sock
render: {backend: egl, gpu: 0}
limits: {actions: 1000, reserve: 50, programs: 16, seconds: 5400}
```

```bash
# 在终端 A 按单卡配置启动 LIBERO-PRO 会话并保持运行。
roz run --config runs/vla.yaml --run runs/vla

# 在终端 B 执行六轮图像分割和 VLA 控制，检查同卡运行情况。
roz exec examples/libero_single_gpu.py --run runs/vla
# 在终端 B 结束会话并封存单卡联调记录。
roz finish --run runs/vla
```

该程序检查 6 轮分割与动作是否全部执行，每轮 50 个策略步，另有 10 步初始化。
