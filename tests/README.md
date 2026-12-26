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

## 默认回归

在仓库根目录执行。需要 Python 3.12 和 Node.js，默认不请求模型。

```bash
python -m pip install -e '.[agent,learning,perception]'
export PYTHONPATH="$PWD/src:$PWD"
python -m unittest discover -s tests -v
node --test tests/web/*.cjs
python -m roz.checks
python -m scripts.benchmarks
```

记录通过、失败和跳过数量。按[原生说明](native/README.md)补测跳过项，同一用例只计一次。BEHAVIOR 协议在独立环境执行。

## 验收

开发结束按[信息边界](../docs/development/information-access.md)核对输入、拒绝路径和终局隔离。带对照权限的夹具只用于验证实现。正式任务看[逐题成绩](../docs/benchmarks/README.md)。
