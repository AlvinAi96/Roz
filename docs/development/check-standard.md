# 自动检查编写规范

先找能在动作下发前阻止它的代码。规则表负责声明和筛选，宿主、桥接器或控制器在实际执行点调用判据。

| 内容 | 位置 |
|---|---|
| 规则字段、事件和处置 | [schema.py](../../src/roz/checks/schema.py) |
| 依赖与阶段筛选 | [registry.py](../../src/roz/checks/registry.py) |
| 跨基准检查 | [checks/common](../../src/roz/checks/common/README.md) |
| 专属检查 | [对应基准](../../src/roz/benchmarks/README.md) 的 `checks/` 和 `tools.json` |
| 当前默认值 | [生成清单](../../src/roz/checks/README.md) |

## 增加一条检查

1. 给出唯一事件码、触发阶段、关联操作和执行方。说明输入来源、类型、单位、缺测行为、阈值依据和等号归属。
2. 区分立即暂停任务与拒绝本次请求后继续。分别定义当前动作是否下发、何时可恢复、模型可见提示和宿主证据。
3. 实现判据，在实际执行点调用。注册规则和依赖，只对具备所需输入的操作开放。
4. 测试正常、边界、异常和缺测四种输入。核对真实下发次数、可见字段和其他基准的隔离。
5. 更新所属目录 README、上级索引、模型说明、生成清单和版本摘要。[同步项](extension-guide.md)

## 两个例子

- [BEHAVIOR 首次观察](../../src/roz/benchmarks/behavior/checks/protocol.py)　在没有观测时拒绝非空操作，提示先观察。检查[桥接器](../../src/roz/benchmarks/behavior/bridge.py)确实没有发动作。取得首帧后可以继续。
- [RoboTwin 跟踪误差](../../src/roz/benchmarks/robotwin/checks/README.md)　改阈值时同步单位和临界值样例。新操作会发关节命令时，更新 `RULE.operations` 并逐步核对反馈。

## 提交前

```bash
export PYTHONPATH=src:.
python -m roz.benchmarks
python -m roz.checks --write
python -m unittest discover -s tests -p 'test_checks.py' -v
python -m unittest discover -s tests -v
python scripts/robodojo/run.py check
```

`--write` 重建生成页。检查 [RoboDojo 的策略摘要](../../scripts/robodojo/protocol/sensor_policy.json)和 [BEHAVIOR 的冻结清单](../../scripts/behavior/protocol.py)。触及在线行为时按[信息接入规范](information-access.md)重新验收。
