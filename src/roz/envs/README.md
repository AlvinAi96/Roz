# 单臂环境适配

`roz backends` 读取[注册表](registry.py)。启动任务时，[环境工厂](__init__.py)按名称创建实例，由 [threaded.py](threaded.py) 在所属线程访问模拟器。[现有任务和控制器](../../../docs/guides/backends.md)

## 增加环境

1. 按 [Backend](base.py) 实现复位、观测、控制、结束和资源释放。参考 [tabletop](tabletop.py)、[Robosuite](robosuite.py) 或 [LIBERO-PRO](libero_pro.py)。
2. 在注册表中声明场景族、机器人、夹爪、控制器和初态范围。相同场景的不同控制方式共用场景键。
3. 只公开获准的传感器、标定和本体反馈。机器人运动学见 [robot_kinematics.py](robot_kinematics.py)。原生判据与检查点只供宿主使用。
4. 同步[基准配置](../benchmarks/README.md)、安装说明和测试。核对坐标系、深度单位、关节顺序、动作维数和步数。

先验证复位和单步反馈，再做同种子回放。无法恢复的环境应明确拒绝，避免从其他初态继续。[原生测试](../../../tests/README.md)
