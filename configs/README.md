# 启动配置

在根目录运行 `roz run --config configs/tabletop.yaml`。省略 `--run` 时自动在 runs 下新建目录。
同一配置可以启动多个会话，每个会话单独计时和扣费。

| 文件 | 用途 |
|---|---|
| [tabletop.yaml](tabletop.yaml) | 无需显卡或模型的手动会话，先读这个文件 |
| [libero_can_manual.yaml](libero_can_manual.yaml) | 关节控制的蓝罐抓放，需要本地 SAM 3 与 PyRoki，使用固定程序 |
| [libero_pro_eval.yaml](libero_pro_eval.yaml) | 同一蓝罐任务的两个初态，运行固定脚本 `can_to_basket.py`，需手动配置服务 |
| [libero_can.yaml](libero_can.yaml) | 指定 swap 任务 0 初态 0，**会启动在线 Codex**。用于单会话调试，默认 16 段，未配置分割和逆解服务 |
| [requirements-native.lock.txt](requirements-native.lock.txt) | 复核原生测试的 Python 依赖，安装方法见[安装说明](../docs/installation.md) |

## 选择评测入口

要运行 Roz C 的 40 题或指定一题，请用[在线评测命令](../README.md#实际跑-libero-pro-benchmark)。它从[任务清单](../artifacts/acceptance/libero-pro-40/tasks.json)读取初态并自动启动分割和逆解服务。上表中的 YAML 示例用于单会话或固定程序调试。

## 怎么改

- `backend` 取自 `roz backends`。LIBERO 的 `seed` 对应套件发布的初态编号。
- `agent` 省略时为 manual。只做本地联调时选用手动配置。
- `render.backend` 选 osmesa 或 egl。前者使用 CPU，后者需确认 gpu 编号与 egl_vendor 文件路径。
- `sensors` 选 rgb 或 rgbd。默认只公开相机和机器人自身信息，原生任务判定留到封存后。
- `limits` 中 actions 是整轮动作上限，reserve 是回位预留，programs 是程序上限，seconds 包括初始化和等待。

[task_options](../src/roz/runtime/config.py) 拒绝重复键和未知字段，返回 [supervise](../src/roz/runtime/host.py) 使用的启动参数。设备选择在创建子进程前生效，实际参数保存在运行目录的 host-launch.json。

## 验证

```bash
python -m unittest discover -s tests -p test_task_config.py -v
```

预期错误配置被拒绝，两个轻量会话各自的动作步数为 1 和 0。该测试只解析罐头配置，不启动在线模型。

可在 limits 下设置正数 `cost_warning_usd`。已知费用累计达到阈值时记录一次 cost_warning，任务继续运行。供应方没有报告费用时总额保持未知。

可选字段 `sam3_socket` 指向本机分割服务的绝对套接字路径。服务独立启动，未配置时 measure 返回 UNKNOWN。真实模型联调进度见[里程碑](../MILESTONES.md)。

使用 JOINT_POSITION 时，`pyroki_socket` 指向本机逆解服务。[批次配置](libero_pro_eval.yaml) 把设备、服务和并发数放在 devices 下。它走固定程序，默认评测两个独立初态；服务路径要和本机实际启动位置一致。冻结、启动及续跑见[批量评测](../src/roz/eval/README.md)。

可选 `vla_socket` 为独立 π₀.₅ 服务的绝对地址。`vla_seed` 控制同一步的采样噪声。批次用例在 devices 下填写它们。服务没有启动时固定传统程序可以照常运行。

单卡组合部署时，把渲染、SAM 3 和 π₀.₅ 设到同一设备。先按 `concurrency: 1` 确认服务和渲染正常，再使用实测资源有余量的并发数。
