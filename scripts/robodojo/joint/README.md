# RoboDojo 双臂控制程序

[自动检查](../../../src/roz/benchmarks/robodojo/checks/README.md)　hold 请求在入队前核对剩余步数。

[本基准注册与技能](../../../src/roz/benchmarks/robodojo/README.md) · [信息接入检查](../../../docs/information-access.md)

[复现入口](../README.md) · [扩展规范](../../../docs/extension-guide.md)

从 [planner.py](planner.py) 的 TOOL、BASE 和 Planner._handle 开始。像素测量看 [geometry.py](geometry.py)，动作解析与执行看 [motion.py](motion.py)。只在本协议内增加字段。双臂共享算法先核对位姿、夹爪和反馈含义。

例如首次观察传 `{"goal":"观察","program":"[]"}`，检查头部和双腕图像。新增动作时同时更新参数检查、模型说明和这里的例子。测试省略一臂时保持、非法目标不下发、partial 后读取实测状态、jaw_deferred 时不宣称夹爪已动作。修改部署内容时核对 [deploy.yml](deploy.yml) 与上级复现说明。
