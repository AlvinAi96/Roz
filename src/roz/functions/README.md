# 工具共用的计算函数

## 模块职责

模型调用 `triangulate`，要求从两张图里找出同一个点的位置。[感知工具](../tools/perception/common/sensing.py) 先取出两台相机的标定，再调用 [stereo.py](geometry/stereo.py) 计算三维坐标和误差。

这里保存的是这类可复用的内部计算。模型能调用哪些工具，由[基准配置](../../../configs/README.md)决定。

## 按问题找代码

| 想解决什么问题 | 从哪里读 |
|---|---|
| 杯口在哪里？换个视角还能找到它吗？ | [几何计算](geometry/README.md) |
| 夹爪现在在哪里？要到目标点，各关节该转多少？ | [运动学](kinematics/README.md) |
| 这次抓取对应哪一帧、哪个物体？动作停在哪一步？ | [观测与动作记录](evidence/README.md) |

## 新增函数

多个工具需要相同计算时，选上面的目录。只服务一个工具的辅助函数留在该工具旁。要让模型直接调用，按[新增工具](../tools/README.md)的步骤配置授权和参数检查。

修改函数时核对所有调用方，特别是坐标系、单位、缺失输入和过期观测。同步子目录的脚本表及[测试](../../../tests/tools/README.md)。

[源码导航](../README.md) · [扩展说明](../../../docs/development/extension-guide.md)
