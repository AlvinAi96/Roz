# 安装

在 Linux 上准备 Git、[uv](https://docs.astral.sh/uv/) 和 Python 3.12。运行数据、模型和外部仓库放在项目外。只想试一条指令时，先跑[首页示例](../../README.md#4-示例运行)。

## 开跑前检查

只试[入门示例](../../examples/README.md)时跳过本节。跑仿真前，在准备存放数据的目录执行以下命令。

```bash
df -h .
free -h
nvidia-smi --query-gpu=index,name,memory.free,memory.total --format=csv
```

`df -h .` 查看数据盘剩余空间，`free -h` 查看主机可用内存，`nvidia-smi` 查看每张显卡的可用显存。多卡服务器上先确认其他训练是否会自动占用空闲卡。仿真刚启动时显存占用较低，开始渲染、分割或规划后还会增加。

下表列出[本次评测](../benchmarks/README.md)运行单题时的显存和主机内存占用，最后一列是每套基准安装后占用的磁盘空间。两列显存峰值可能出现在不同时刻，不能直接相加。选显卡请参考[首页的主卡显存峰值](../../README.md#2-最低运行要求与硬件选型)。

| 基准 | 回合 | 仿真与规划显存峰值 | SAM 3 显存峰值 | 主机内存占用 | 安装后磁盘占用 |
|---|---:|---:|---:|---:|---:|
| LIBERO-PRO | 40 | 1.1 GiB | 6.0 GiB | 7.3 GiB | 13.2 GiB |
| RoboTwin | 50 | 2.9 GiB | 6.0 GiB | 7.3 GiB | 16.0 GiB |
| RoboDojo | 34 | 10.1 GiB | 未用 | 11.0 GiB | 69.4 GiB |
| BEHAVIOR | 10 | 13.5 GiB | 未用 | 9.4 GiB | 66.4 GiB |

- **显存**　用 NVML 约每秒采样一次，只统计本题进程树在主卡上的显存占用。前两套基准的仿真与规划列只统计同时识别到 SAM 3 的样本，首页的主卡显存峰值取自所有样本。多卡机器上，BEHAVIOR 还在其他卡建立上下文，单张副卡实测最高约 0.4 GiB，副卡合计最高约 1.2 GiB。共享机器上，启动前还要检查副卡余量。单独导出录像时的显存峰值为 1.5 GiB。
- **主机内存**　约每 8 秒合计一次进程的 PSS，共享页按比例分摊。未计整台服务器的文件缓存和其他作业。
- **安装后磁盘占用**　用 `du` 统计仿真环境、任务资产及所需服务的目录大小。两套共用的 SAM 3 各计一次。未计下载缓存、运行记录和未安装的其他场景。

## 单臂仿真

从 Roz 根目录运行。已有 `.venv` 时，直接从激活环境那行开始。

```bash
# 创建 Python 3.12 虚拟环境。
uv venv --python 3.12 --seed .venv
# 激活本地环境。
source .venv/bin/activate
# 安装 Roz 和 Robosuite 仿真依赖。
python -m pip install -e '.[agent,robosuite]'
# 列出本地会话可用的环境和控制器。
roz backends
# 使用 OSMesa 离屏渲染。
export MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa
# 启动 Panda 抓取任务，将记录保存到新目录。
roz host --backend robosuite-lift --run ../first-panda
```

需要 OSMesa。用显卡评测时按[测试说明](../../tests/README.md)改用 EGL。每次运行给一个新目录。

## LIBERO-PRO

```bash
git clone https://github.com/uynitsuj/LIBERO-PRO.git ../Roz-LIBERO-PRO
git -C ../Roz-LIBERO-PRO checkout --detach 47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a
python -m pip install -r configs/requirements-native.lock.txt
python -m pip install -e ../Roz-LIBERO-PRO -e '.[agent,robosuite,libero]'
roz host --backend libero-tomato --run ../first-libero --sensors rgbd
```

Roz 会在导入 LIBERO 前创建临时配置。直接指定任务可用 `libero-task:libero_10:0:joint`，种子选择发布的初态编号 0–49。

另开终端并激活相同环境。下面的策略使用已登录的 Codex CLI，会消耗额度。直接启动策略模块时，若未设置 `ROZ_CODEX_MODEL_CONFIG`，会沿用本机 Codex 的模型设置。复现评测请用[单臂启动脚本](../../scripts/libero/README.md)，它从[策略配置](../../configs/policy.json)固定模型和推理强度。

```bash
python -m roz.benchmarks.libero.policy --run ../first-libero --codex codex
roz view --run ../first-libero
```

其他环境按各自版本安装。[RoboTwin](../../scripts/robotwin/README.md) · [RoboDojo](../../scripts/robodojo/README.md) · [BEHAVIOR](../../scripts/behavior/README.md)

## 可选服务

为每项服务准备独立环境。将 `MODEL_DIR` 设为权重目录的绝对路径，`SAM_PYTHON` 和 `IK_PYTHON` 设为对应解释器的绝对路径。在运行评测的终端中导出这些变量。

```bash
export SAM_PYTHON IK_PYTHON
export SAM_WEIGHTS="$MODEL_DIR/sam3/sam3.pt"
```

`scripts/libero/run.py --run` 会自行启动和关闭 SAM 3 与 PyRoki。手动运行以下服务时，先创建权限为 700 的 `$HOME/.local/run/roz` 目录，服务就绪后再在配置中填写 socket 绝对路径。

| 模型 | 上游版本 | 推理所需文件 |
|---|---|---|
| [SAM 3](https://huggingface.co/facebook/sam3/tree/3c879f39826c281e95690f02c7821c4de09afae7) | `3c879f3` | sam3/sam3.pt |
| [RLinf π₀.₅](https://huggingface.co/RLinf/RLinf-Pi05-LIBERO-130-fullshot-SFT/tree/6222623f635769bfc73c9472e29fab9b7fd8e027) | `6222623` | RLinf-Pi05-LIBERO-130-fullshot-SFT 下的 model.safetensors、physical-intelligence/libero/norm_stats.json |

两套权重齐全时，用 `python scripts/review/verify_models.py "$MODEL_DIR"` 核对文件。

### SAM 3

[源码版本](https://github.com/Max-Fu/sam3/tree/6fe87d64a5beb9084923d7a9e002741178635b09)配合 PyTorch 2.9.1、torchvision 0.24.1、numpy 1.26.4、opencv-python-headless 4.11.0.86。配置项为 `sam3_socket`。

```bash
"$SAM_PYTHON" -I src/roz/tools/perception/common/sam3_service.py \
  --weights "$SAM_WEIGHTS" --gpu 0 --socket "$HOME/.local/run/roz/sam3.sock"
```

<details>
<summary>Python 3.12 下 decord 0.6.0 安装失败</summary>

若 `pip check` 报 cp36 平台标签不兼容，在独立目录编译。该配置只生成共享库，回放视频仍需带编码器的 FFmpeg。

```bash
# 在新建的依赖目录中执行。SAM_PYTHON 使用绝对路径。
prefix="$PWD/ffmpeg-local"
curl -fLO https://ffmpeg.org/releases/ffmpeg-4.4.5.tar.xz
tar xf ffmpeg-4.4.5.tar.xz
(
  cd ffmpeg-4.4.5 &&
  ./configure --prefix="$prefix" --disable-x86asm --disable-static --enable-shared \
    --disable-doc --disable-programs --disable-autodetect --disable-encoders \
    --disable-muxers --disable-network &&
  make -j4 && make install
)
git clone https://github.com/dmlc/decord.git
cd decord
git checkout d2e56190286ae394032a8141885f76d5372bd44b
git submodule update --init --recursive
cmake -B build -DCMAKE_BUILD_TYPE=Release -DUSE_CUDA=OFF -DFFMPEG_DIR="$prefix" \
  -DCMAKE_BUILD_RPATH="$prefix/lib" -DCMAKE_SHARED_LINKER_FLAGS=-Wl,--disable-new-dtags
cmake --build build --parallel 4
"$SAM_PYTHON" -I -m pip install --no-build-isolation --no-deps --force-reinstall ./python
"$SAM_PYTHON" -I -m pip check
"$SAM_PYTHON" -I -c 'from decord import VideoReader'
```

</details>

### PyRoki

CPU 逆解服务。首个请求会编译，配置项为 `pyroki_socket`。在 Roz 根目录运行。

```bash
"$IK_PYTHON" -I -m pip install 'jax[cpu]==0.6.2' jaxlie==1.5.0 jax_dataclasses==1.6.3 yourdfpy==0.0.60 \
  'jaxls @ git+https://github.com/brentyi/jaxls.git@50a58be88c5ef74532f09e3f55268b4f02c490e3' \
  'pyroki @ git+https://github.com/chungmin99/pyroki.git@388e43e1fc0d0ee382968d3dd72970fd62a0450c' -e .
"$IK_PYTHON" -I -m pip check
"$IK_PYTHON" -I -u -m roz.tools.planning.single.pyroki_service --socket "$HOME/.local/run/roz/ik.sock"
```

### π₀.₅

按 [RPent](https://github.com/RLinf/RPent/tree/8078653fc4e45f7ec6056ed4f9904909c32b1289) 的观测格式调用 RLinf OpenPI。配置项为 `vla_socket`。首次运行需下载 tokenizer，离线使用前准备好 `OPENPI_DATA_HOME`。

```bash
uv venv --python 3.12 ../Roz-vla-venv
uv pip install --python ../Roz-vla-venv/bin/python \
  'rlinf @ git+https://github.com/RLinf/RLinf.git@2348ece3df113874671478be1360ae3115b346e3' \
  'rpent-openpi @ git+https://github.com/RLinf/openpi.git@a560f4dd8205b8423ecd4c8a0fabb5f54140b8a0' \
  'openpi-client @ git+https://github.com/RLinf/openpi.git@a560f4dd8205b8423ecd4c8a0fabb5f54140b8a0#subdirectory=packages/openpi-client' \
  torch==2.7.1 numpy==1.26.4 opencv-python==4.11.0.86 transformers==4.57.6
uv pip check --python ../Roz-vla-venv/bin/python
OPENPI_DATA_HOME="$HOME/.cache/roz/openpi" PYTHONPATH="$PWD/src" \
  ../Roz-vla-venv/bin/python -m roz.tools.action.single.vla_service \
  --checkpoint "$MODEL_DIR/RLinf-Pi05-LIBERO-130-fullshot-SFT" \
  --gpu 0 --socket "$HOME/.local/run/roz/vla.sock"
```
