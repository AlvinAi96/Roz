# 选择测试

## 模块职责

按改动范围选择测试，区分离线检查和需要真实仿真环境的验证。

| 改动 | 目录 |
|---|---|
| 模型调用、程序、权限、经验隔离 | [agent](agent/README.md) |
| 配置、工具注册、基准协议与故障处理 | [benchmarks](benchmarks/README.md) |
| 感知、规划、操作、验证和内部函数 | [tools](tools/README.md) |
| 会话、预算、存档、进程和记录 | [runtime](runtime/README.md) |
| 任务划分、并发、用量和计分 | [evaluation](evaluation/README.md) |
| 仿真器、传感器和机器人联调 | [native](native/README.md) |
| 回放、终局可见性和时间线 | [web](web/README.md) |

每个目录列出测试文件、核对内容和单独运行命令。新增、迁移或移除测试时同步更新所在目录的 README。

## 安装测试依赖

在仓库根目录激活[入门环境](../README.md#3-环境搭建)。以下命令用项目锁定的版本安装测试所需的库。SciPy 负责位姿计算，OpenCV 用于视觉跟踪，MuJoCo 用于几何检查。

```bash
# 按锁定的版本约束安装 Roz 和离线测试所需的依赖。
python -m pip install -c configs/requirements-native.lock.txt \
  -e '.[agent,learning,perception]' scipy opencv-python mujoco

# 让测试优先加载当前分支的源码和仓库内的脚本。
export PYTHONPATH="$PWD/src:$PWD"
```

## 离线回归测试

修改代码后，运行以下测试，检查已有功能是否仍然正常工作，及时发现新改动引入的问题。

需要 Python 3.12 和 Node.js。全程用 CPU，无需模型账户或仿真资产。

```bash
# 运行默认 Python 测试，未启用的原生仿真用例会跳过。
python -m unittest discover -s tests -v

# 用 Node.js 测试回放页面的时间线和播放逻辑。
node --test tests/web/*.cjs

# 根据默认配置生成并打印运行时检查说明，保留现有文件。
python -m roz.checks

# 核验四套基准的任务清单并显示各自的回合数。
python -m scripts.benchmarks
```

**怎样读结果**　以 [`b6f6655`](https://github.com/AlvinAi96/Roz/commit/b6f66550d889b403d33ddb80969ce999e705b41e) 的独立环境为例，Python 通过 478 项、跳过 27 项，网页通过 4 项。其中 24 项需要单臂仿真或配套服务，另 3 项需要 R1 Pro 环境。若跳过更多，先看每一项的原因。

[原生测试](native/README.md#启用仿真用例)会补跑这 27 项。BEHAVIOR 另有 14 项协议测试，需单独执行。重复运行的用例只计一次。

## 验收

开发结束按[信息边界](../docs/development/information-access.md)核对输入、拒绝路径和终局隔离。带对照权限的夹具只用于验证实现。正式任务看[逐题成绩](../docs/benchmarks/README.md)。
