# 感知

[工具总览](../README.md) · [common](common/README.md) · [扩展规范](../../../../docs/development/extension-guide.md)

输入只接受已声明的图像、标定与传感器。写清像素原点和深度单位。 common/depth.py 接收毫米深度和选点，返回米制坐标，缺深度时返回空值。

新增操作先核对[基准清单](../../benchmarks/README.md)。按实际臂型进入子目录，补充输入、结果、错误、依赖和预算说明。测试需含正常、错误和未获授权三种情况，见[验证入口](../../../../tests/README.md)。
