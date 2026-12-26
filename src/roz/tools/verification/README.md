# 检查

## 模块职责

根据本轮可见证据判断动作是否达到预期。仿真终局由宿主单独评分。

- [`single`](single/README.md) 用单臂试提前后的观测核对持物表面是否随动。
- `multi` 放依赖双臂协作关系的检查。当前双臂跟踪异常由 [RoboTwin](../../benchmarks/robotwin/checks/README.md) 处理，未单设目录。
- [`common`](common/README.md) 核对目标身份、可见位置关系、抓放结果和工具对齐。

区分证据不足、未检查与明确失败。检查结果不得传入奖励或原生成功标记。

[工具总览](../README.md) · [宿主检查](../../checks/README.md) · [信息边界](../../../../docs/development/information-access.md)
