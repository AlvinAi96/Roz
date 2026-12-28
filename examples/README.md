# 运行示例

## 模块职责

用可运行的小任务演示如何发指令、取得反馈和查看结果。

从仓库根目录执行，先按[首页](../README.md)安装 Roz。[本地练习配置](../configs/README.md#本地练习)放在 `configs/examples/`，本目录存放示例程序和 Notebook。示例只供开发验证，和正式评测分开。

## 1. 先跑一步

[打开 Notebook](quickstart.ipynb)。选安装了 Roz 的 Python 内核，依次运行四个代码单元。预期两条记录均为 `completed 1 FAIL`。也可以在两个终端里逐步操作。

终端 A 启动会话并保持运行。重复试跑请更换目录。

```bash
roz run --config configs/examples/tabletop.yaml --run runs/first
```

终端 B 激活同一环境并执行。

```bash
source .venv/bin/activate
roz observe --run runs/first
roz exec examples/first_step.py --run runs/first
roz finish --run runs/first
roz report --run runs/first
roz view --run runs/first --port 0
```

[first_step.py](first_step.py) 从 0 步走到 1 步。程序返回 `PASS`，抓取目标未完成，任务返回 `FAIL`。要同时核对两个初态，使用 [evaluation-tabletop.json](evaluation-tabletop.json)。

```bash
mkdir -p runs
OUT=$(mktemp -d)/batch
roz evaluate freeze --spec examples/evaluation-tabletop.json --out "$OUT"
roz evaluate run --plan "$OUT/plan.json"
roz evaluate report --plan "$OUT/plan.json" --summary
```

## 2. 测试独立模块

[learned_probe.py](learned_probe.py) 用合成样本训练小控制器，检查闭环执行。只需 CPU。

```bash
python -m pip install -e '.[learning]'
python examples/learned_probe.py --backend tabletop --run runs/controller
```

[sensor_state_probe.py](sensor_state_probe.py) 在原生仿真里核对抓取或释放后的视觉估计。按[安装说明](../docs/guides/installation.md)配置 Robosuite 和渲染器。

```bash
python examples/sensor_state_probe.py runs/held held
python examples/sensor_state_probe.py runs/drop drop
```

## 3. 测试单臂控制

以下两段由 `roz exec` 执行。先安装 LIBERO-PRO 和[外部服务](../docs/guides/installation.md)，填入对应的 socket 绝对路径。会话结束后用 `roz report --run 目录` 核对动作数。

**[抓罐入篮](can_to_basket.py)** 需要 SAM 3 和 PyRoki。在[手动配置](../configs/examples/libero_manual.yaml)填好地址。

```bash
# 终端 A
roz run --config configs/examples/libero_manual.yaml --run runs/can
# 终端 B
roz exec examples/can_to_basket.py --run runs/can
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
# 终端 A
roz run --config runs/vla.yaml --run runs/vla
# 终端 B
roz exec examples/libero_single_gpu.py --run runs/vla
roz finish --run runs/vla
```

该程序检查 6 轮分割与动作是否全部执行，每轮 50 个策略步，另有 10 步初始化。
