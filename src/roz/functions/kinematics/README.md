# 运动学函数

| 文件 | 用途 |
|---|---|
| [hardware_fk.py](hardware_fk.py) | 根据机器人结构与关节读数计算正运动学 |
| [solver.py](solver.py) | 计算旋转误差，迭代求解关节位置 |
| [pose_ik.py](pose_ik.py) | 转换目标参考系，调用逆解服务并核对正解 |

改动时核对长度、角度、关节顺序和参考系。见[规划测试](../../../../tests/tools/test_planning.py)和[相机标定测试](../../../../tests/native/test_camera_fk.py)。
