# 安装与运行

建议 Python 3.12、Linux。核心配置依赖 PyYAML，MuJoCo 离屏运行还需要系统已有的
EGL 或 OSMesa。依赖缺失时应先由机器维护者配置，不由 Roz 修改系统驱动。

```sh
git clone https://github.com/AlvinAi96/Roz.git
cd Roz
python3.12 -m venv .venv
# 若系统未提供 ensurepip，可用已安装的 uv：uv venv --python python3.12 --seed .venv
.venv/bin/python -m pip install -e '.[robosuite,learning]'
.venv/bin/roz backends
MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa .venv/bin/roz host \
  --backend robosuite-lift --run runs/first-panda
.venv/bin/roz view --run runs/first-panda
```

OSMesa 仅 CPU 渲染，无需 CUDA。首次导入/Numba 编译较慢，也计入任务时间预算。
OSC 控制与关节控制的动作维度不同，请先读 `roz backends` 和 backend 文档。
Robosuite 1.4.0 的包元数据未声明其导入使用的 termcolor，Roz 的 robosuite extra
显式补充该依赖。仅运行首页示例可只安装 `-e .`。

## LIBERO-PRO 可选依赖

带任务资产的源码体积较大，单独安装到自己管理的目录。启动仿真不需要 PyTorch 或演示数据。`roz backends` 列出常用别名，也可在 `backend` 中按上游任务表选用 `libero-task:<套件>:<任务编号>:<osc或joint>`，如 `libero-task:libero_10:0:joint`。`seed` 选择发布初态中的索引，范围是 0 到 49。已有场景资产的验收状态见[开发进度](../MILESTONES.md)。

```sh
git clone https://github.com/uynitsuj/LIBERO-PRO.git ../Roz-LIBERO-PRO
git -C ../Roz-LIBERO-PRO checkout 47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a
.venv/bin/python -m pip install -e ../Roz-LIBERO-PRO
.venv/bin/python -m pip install -e '.[robosuite,libero]'
MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa .venv/bin/python \
  -m roz host --backend libero-tomato --run runs/first-libero
```

不要先在同进程手动 import libero，Roz 会在导入前提供临时配置，防止官方初始化
提示写入用户目录。官方资源只读；不自动下载或替换它们。冻结评测会核验整个
任务包/资源和关键原生依赖。启动失败、版本不兼容应保留日志，不能视作任务失败
后无限重试或偷偷更换初始状态。

默认 `privileged=false, task_prior=false, trusted_code=false, sensors=rgbd`。
上面的host会持续运行；从另一个终端调用observe/plan/execute，结束后用view。
`demo` 与 [libero_probe.py](../examples/libero_probe.py) 是显式特权对照；不能作为新默认使用示例或成绩。

实际产品模型策略需要已安装且已认证的 Codex CLI，默认沿用用户模型选择：

```sh
# 先在终端1启动host，再在终端2调用；每例用全新run目录
MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa .venv/bin/roz host \
  --backend libero-tomato --run runs/sensor-development --sensors rgbd
.venv/bin/python -m roz.agent.codex --run runs/sensor-development --codex codex
```

产品客户端建立独立临时profile，只用已有认证symlink，不复制/输出凭据。
不注入开发文档/历史代码/任务配方；实际额外工具调用令episode无效。
CLI仍可能展示内置工具定义，不能将其宣称为完全OS安全沙箱。
RGB-only 用 `--sensors rgb`，深度工具会根据观测权限显示不可用。40 题采用公开 RGB-D，见[验收记录](../artifacts/acceptance/libero-pro-40.md)。

本机验证的 Linux/Python 3.12 传递依赖版本见
`configs/requirements-native.lock.txt`（不包含 editable 的 Roz/LIBERO 源码）。可先用
`pip install -r configs/requirements-native.lock.txt` 固定这些包，再安装对应源码。
此清单不包含系统 OSMesa/EGL，也不保证其他 Python/操作系统的二进制兼容。

LIBERO-PRO 原生测试需开启 `ROZ_TEST_LIBERO=1`。包含 SAM 3 和 PyRoki 的完整测试见[测试说明](../tests/README.md)。
生成程序默认由有限AST解释器运行，并有CPU/内存/墙钟限额；它不是完整OS安全沙箱。
旧unrestricted Python仅显式三开关 `--privileged --task-prior --trusted-code` 可用。

## 从源码归档复核测试

源码归档包含测试、脚本、示例、技能、原生依赖锁、模块指南和公开的 40 题验收附件。
在解压目录运行测试，保留该目录结构。先按上文准备 Python 环境和固定版本
LIBERO-PRO，再从解压目录安装本包。以下命令使用已激活的独立虚拟环境和 OSMesa。与正式评测对照时应使用[相同的 EGL 渲染配置](../tests/README.md#复查与正式评测一致的渲染路径)，尤其要注意分割候选数量可能不同。

```sh
python -m pip install -r configs/requirements-native.lock.txt
python -m pip install --no-deps .
python -m pip check
PYTHONPATH= PYTHONNOUSERSITE=1 MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa \
  CUDA_VISIBLE_DEVICES= ROZ_TEST_LIBERO=1 ROZ_TEST_ROBOSUITE=1 \
  python -m unittest discover -s tests -v
```

回放分支的 JavaScript 测试另需 Node.js，在解压目录执行 `node --test tests/test_playback.cjs tests/test_timeline.cjs`。

安装 wheel 可获得运行时、操作 Skill 和回放页面。浏览[公开观测图](../artifacts/acceptance/libero-pro-40.md)无需仿真。已发布的[双视角视频](../artifacts/acceptance/libero-pro-40/replay/index.html)可直接在本地观看。新批次可从完整封存另行[渲染](../README.md#3-看成绩和可视化回放)。

## 语义分割与 VLA 权重

基本会话无需这两个模型。首次用本地模型前，把权重放到仓库外，保留下面两个子目录。

| 模型 | 上游版本 | 推理所需文件 |
|---|---|---|
| [SAM 3](https://huggingface.co/facebook/sam3/tree/3c879f39826c281e95690f02c7821c4de09afae7) | `3c879f3` | sam3/sam3.pt |
| [RLinf π₀.₅](https://huggingface.co/RLinf/RLinf-Pi05-LIBERO-130-fullshot-SFT/tree/6222623f635769bfc73c9472e29fab9b7fd8e027) | `6222623` | RLinf-Pi05-LIBERO-130-fullshot-SFT 下的 model.safetensors、physical-intelligence/libero/norm_stats.json |

下载完成后，执行 `python scripts/verify_models.py 模型根目录`。
脚本按字节数和上游对象摘要检查三个文件。只校验文件，无法证明模型已经加载。

SAM 3 服务需另装 PyTorch 和 SAM 3，使用独立 Python 3.12 环境。
服务入口是 [sam3_service.py](../src/roz/tools/sam3_service.py)，下例中 `SAM_PYTHON` 指向该环境的 Python，`MODEL_DIR` 指向模型根目录。

```bash
"$SAM_PYTHON" -I src/roz/tools/sam3_service.py \
  --weights "$MODEL_DIR/sam3/sam3.pt" --gpu 0 --socket "$HOME/.local/run/roz/sam3.sock"
```

启动成功后，在任务配置的 sam3_socket 字段填写对应的绝对路径。启动时使用 `-I` 隔离其他 Python 路径，避免把同名客户端当作模型包导入。

### 分割环境的版本与 decord

本轮实测使用 Python 3.12、torch 2.9.1、torchvision 0.24.1、numpy 1.26.4、opencv-python-headless 4.11.0.86 和 [SAM 3 源码](https://github.com/Max-Fu/sam3/tree/6fe87d64a5beb9084923d7a9e002741178635b09)。源码和模型权重分开安装。只在独立环境里安装分割依赖。部分模块在导入时会加载 decord。

本机下载的 decord 0.6.0 发行包文件名含 py3，包内标签却为 cp36，Python 3.12 下 `pip check` 报平台不兼容。遇到同样情况，可按下例从源码构建。需要 CMake、C++ 编译器、Make、Git 和已安装 setuptools、wheel、pip 的独立 Python。路径选在仓库外，保留编译好的 FFmpeg 共享库。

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

这套 FFmpeg 配置只用于分割依赖。生成回放视频时仍用主环境的编码器。

## PyRoki 逆运动学服务

单独使用 Python 3.12 环境。PyRoki 在 CPU 上运行，按硬件模型缓存编译结果。以下命令在仓库根目录执行，`IK_PYTHON` 指向该虚拟环境的 Python。

```bash
"$IK_PYTHON" -I -m pip install 'jax[cpu]==0.6.2' jaxlie==1.5.0 jax_dataclasses==1.6.3 yourdfpy==0.0.60 \
  'jaxls @ git+https://github.com/brentyi/jaxls.git@50a58be88c5ef74532f09e3f55268b4f02c490e3' \
  'pyroki @ git+https://github.com/chungmin99/pyroki.git@388e43e1fc0d0ee382968d3dd72970fd62a0450c' -e .
"$IK_PYTHON" -I -m pip check
"$IK_PYTHON" -I -u -m roz.tools.pyroki_service --socket "$HOME/.local/run/roz/ik.sock"
```

任务配置中把 pyroki_socket 写成对应绝对路径。首个请求会编译模型，服务异常或逆解复核失败时不产生轨迹。关节控制使用 `libero-swap-can-joint`。原有 `libero-swap-can` 仍使用 OSC_POSE。两者计步单位相同，动作空间不同。

## π₀.₅ 推理服务

模型适配采用 RPent 的 LIBERO 观测格式和 RLinf 的 OpenPI 推理入口。代码对应 [RPent 8078653](https://github.com/RLinf/RPent/tree/8078653fc4e45f7ec6056ed4f9904909c32b1289)、[RLinf 2348ece](https://github.com/RLinf/RLinf/tree/2348ece3df113874671478be1360ae3115b346e3) 和 [OpenPI 分支 a560f4d](https://github.com/RLinf/openpi/tree/a560f4dd8205b8423ecd4c8a0fabb5f54140b8a0)。以下为独立安装入口。本机实测独立环境使用 Python 3.12、PyTorch 2.7.1。

```bash
uv venv --python 3.12 ../Roz-vla-venv
uv pip install --python ../Roz-vla-venv/bin/python \
  'rlinf @ git+https://github.com/RLinf/RLinf.git@2348ece3df113874671478be1360ae3115b346e3' \
  'rpent-openpi @ git+https://github.com/RLinf/openpi.git@a560f4dd8205b8423ecd4c8a0fabb5f54140b8a0' \
  'openpi-client @ git+https://github.com/RLinf/openpi.git@a560f4dd8205b8423ecd4c8a0fabb5f54140b8a0#subdirectory=packages/openpi-client' \
  torch==2.7.1 numpy==1.26.4 opencv-python==4.11.0.86 transformers==4.57.6
uv pip check --python ../Roz-vla-venv/bin/python
OPENPI_DATA_HOME="$HOME/.cache/roz/openpi" PYTHONPATH="$PWD/src" \
  ../Roz-vla-venv/bin/python -m roz.tools.vla_service \
  --checkpoint "$MODEL_DIR/RLinf-Pi05-LIBERO-130-fullshot-SFT" \
  --gpu 0 --socket "$HOME/.local/run/roz/vla.sock"
```

等服务打印模型摘要再启动任务。在 YAML 中添加对应的 `vla_socket`。服务无法复核模型文件时直接退出。整轮传统程序允许 VLA 请求数为零。

首次运行需下载 OpenPI 的 tokenizer。可用 `OPENPI_DATA_HOME` 指定缓存目录，离线部署时先在有网络的机器准备该缓存。
