# 操作

[工具总览](../README.md) · [multi](multi/README.md) · [single](single/README.md) · [扩展规范](../../../../docs/development/extension-guide.md)

所有下发都经过调用方预算入口。记录实际步数和中断位置。 single/gripper.py 操作单臂夹爪。multi/transport.py 为双臂持物生成指令，另一手持物时禁止盲目收回。

新增操作先核对[基准清单](../../benchmarks/README.md)。按实际臂型进入子目录，补充输入、结果、错误、依赖和预算说明。测试需含正常、错误和未获授权三种情况，见[验证入口](../../../../tests/README.md)。
