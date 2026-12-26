# 检查

[工具总览](../README.md) · [common](common/README.md) · [single](single/README.md) · [扩展规范](../../../../docs/development/extension-guide.md)

只解释当前证据。真值评分由宿主隔离。 common/alignment.py 使用三个可见点计算间距与横向偏差。深度缺失时要求重新选点。

新增操作先核对[基准清单](../../benchmarks/README.md)。按实际臂型进入子目录，补充输入、结果、错误、依赖和预算说明。测试需含正常、错误和未获授权三种情况，见[验证入口](../../../../tests/README.md)。
