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

# 核验默认清单大小。BEHAVIOR 列出 50 回合，本次评测只取前 10 回合。
python -m scripts.benchmarks
```

**怎样读结果**　以 [`7e4402d`](https://github.com/AlvinAi96/Roz/commit/7e4402d70b84d738eb539f215380a8523ad34395) 为例，默认 Python 测试通过 537 项，跳过 27 项。网页测试通过 4 项。

按[原生测试说明](native/README.md#启用仿真用例)补跑单臂环境的 24 项和 R1 Pro 环境的 3 项。后者另有 15 项协议测试。按用例名去重，共通过 579 项 Python 测试。测试数量不计入评测回合。

## 验收

开发结束按[信息边界](../docs/development/information-access.md)核对输入、拒绝路径和终局隔离。带对照权限的夹具只用于验证实现。正式任务看[逐题成绩](../docs/benchmarks/README.md)。
