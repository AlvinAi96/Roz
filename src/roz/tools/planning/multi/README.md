# 规划 / multi

[上级分类](../README.md) · [扩展规范](../../../../../docs/development/extension-guide.md)

只返回轨迹、候选或拒绝原因。共享的关节路径求解保留在 __init__.py。 归属按依赖多臂接口判断。新增实现后在本页登记并同步基准配置和对应的正常、拒绝测试。

[preview](preview.py) 先通过 control.plan 预检，再由 control.planned_jaws 解释指定手臂的末端姿态。拒绝的候选只报告原因。不得下发动作、查询接触或使用物体真值。
