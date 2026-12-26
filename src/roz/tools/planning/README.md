# 规划

[工具总览](../README.md) · [common](common/README.md) · [multi](multi/README.md) · [single](single/README.md) · [扩展规范](../../../../docs/development/extension-guide.md)

只返回轨迹、候选或拒绝原因。共享的关节路径求解保留在 __init__.py。 multi/preview.py 试算一到四组目标。拒绝项保留原因，不能触发控制。

新增操作先核对[基准清单](../../benchmarks/README.md)。按实际臂型进入子目录，补充输入、结果、错误、依赖和预算说明。测试需含正常、错误和未获授权三种情况，见[验证入口](../../../../tests/README.md)。
