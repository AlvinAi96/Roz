# 工具内部的共享函数

[开发规范](../../../docs/development/extension-guide.md) · [工具入口](../tools/README.md)

- [几何](geometry/README.md) 处理观测区域和坐标变换。
- [运动学](kinematics/README.md) 处理目标姿态和逆解复核。
- [证据](evidence/README.md) 管理抓放观测和当前分支的核对记录。

内部算法由工具显式调用，不因导入而向模型开放。变更参数时同步检查所有调用方，测试单位、输入缺失与异常。专属工具的局部辅助逻辑保留在其模块。
