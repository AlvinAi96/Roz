# 工具与内部函数测试

## 模块职责

检查感知、规划、操作与验证工具的输入、返回值和失败行为。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行感知、规划、操作和验证工具的整组测试。
python -m unittest discover -s tests/tools -v

# 单独检查视觉测量、候选目标复用和过期处理。
python -m unittest discover -s tests/tools -p 'test_measurement.py' -v
```

圆柱抓取和选区抓取各有一项需要[原生仿真](../native/README.md#启用仿真用例)。测试中的对照权限只用于验证实现。

| 文件 | 核对内容 |
|---|---|
| [test_approach.py](test_approach.py) | 用目标点检查指尖接近区域 |
| [test_approach_recovery.py](test_approach_recovery.py) | 模拟近终点停滞，验证恢复条件与替代姿态 |
| [test_cylinder.py](test_cylinder.py) | 从可见圆柱表面生成抓取候选并检查间隙 |
| [test_grasp_check.py](test_grasp_check.py) | 比较夹爪与物体运动，区分随动、空抓和证据不足 |
| [test_learned.py](test_learned.py) | 训练小型控制器，核对输入、版本和闭环执行 |
| [test_manipulation_generalization.py](test_manipulation_generalization.py) | 变换物体和场景，检查方法能否复用 |
| [test_measurement.py](test_measurement.py) | 用同帧及新帧检查测量复用、过期与深度缺失 |
| [test_observed_world.py](test_observed_world.py) | 在可见障碍中检查连杆碰撞和空间索引 |
| [test_payload.py](test_payload.py) | 根据试提前后表面核对持物和碰撞范围 |
| [test_perception.py](test_perception.py) | 检查分割、连通区域、颜色与像素反投影 |
| [test_place_check.py](test_place_check.py) | 对照旋转容器和支撑面，核对放置证据 |
| [test_planning.py](test_planning.py) | 测试逆解、路径可达性和零件间隙，检查控制步预算 |
| [test_profiles.py](test_profiles.py) | 核查后端声明、控制器和硬件能力是否一致 |
| [test_region_grasps.py](test_region_grasps.py) | 由选区生成抓取位姿，检查候选是否仍有效 |
| [test_relative_placement.py](test_relative_placement.py) | 检查相对目标、边缘和接近失败时的处理 |
| [test_remote_policy.py](test_remote_policy.py) | 检查策略服务输入和特权接口隔离 |
| [test_sensor_motion.py](test_sensor_motion.py) | 核对世界坐标、预检和接触前的动作限制 |
| [test_sensor_profile.py](test_sensor_profile.py) | 切换传感器和噪声配置，检查深度缺失时不会回退到真值 |
| [test_stereo.py](test_stereo.py) | 用已知对应点检验双视角几何和纯 RGB 输入 |
| [test_support.py](test_support.py) | 核对水平支撑面和几何索引对应关系 |
| [test_view_adjustment.py](test_view_adjustment.py) | 检查换视角轨迹、逆解复用和障碍余量 |
| [test_visible_geometry.py](test_visible_geometry.py) | 核对视野边界、表面区域、主轴、口沿拟合和局部跟踪 |
| [test_visual_descent.py](test_visual_descent.py) | 限制视觉下探过程中的指尖接触范围 |
| [test_visual_feedback.py](test_visual_feedback.py) | 用图像反馈区分持物、空抓和不可见状态 |
| [test_visual_release.py](test_visual_release.py) | 用合成点云检查松爪高度、偏心夹持、遮挡和失效观测 |
| [test_vla.py](test_vla.py) | 核对策略输入、动作步数和执行中的取消处理 |

[返回测试导航](../README.md)
