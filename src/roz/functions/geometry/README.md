# 从画面计算位置和形状

## 模块职责

把像素和深度转换成机器人能用的位置。抓起物体后，还要估计它占多大空间、有没有挡住目的地，以及换个角度能否看清。

## 在图中找物体

| 脚本名称 | 负责做什么 |
|---|---|
| [stereo.py](stereo.py) | 输入两台相机的标定和同一点的像素坐标，估计三维位置并检查误差。 |
| [visible_instances.py](visible_instances.py) | 把深度像素换算成三维点，估计物体大小或拟合圆形、椭圆形口沿。 |
| [view_projection.py](view_projection.py) | 估算夹爪到视野边界的距离，把物体表面投到另一台相机的画面上。 |
| [support.py](support.py) | 从深度点估计桌面高度，检查机械臂是否会穿过桌面。 |

## 搬动物体

| 脚本名称 | 负责做什么 |
|---|---|
| [object_pose.py](object_pose.py) | 比较物体和落点的位置，旋转手腕时按夹持偏移修正物体中心。 |
| [held_projection.py](held_projection.py) | 结合试提记录和新画面，重新找到夹爪里的同一件物体。 |
| [payload.py](payload.py) | 用夹爪开度和已测表面估计持物范围，供路径规划避障。 |
| [surface_payload.py](surface_payload.py) | 把物体表面换算到夹爪坐标中，估计手臂移动后这些点会在哪里。 |

## 找到并复核落点

| 脚本名称 | 负责做什么 |
|---|---|
| [destination_preparation.py](destination_preparation.py) | 抓取期间先计算可放置区域，松爪前后再用新图核对。 |
| [destination_reprojection.py](destination_reprojection.py) | 用新视角的深度复核之前测得的容器边缘和开口。 |
| [placement_view.py](placement_view.py) | 物体挡住容器边缘时尝试短距离换视角，重新观察持物和落点。 |

## 跟一次放置

[放置工具](../../tools/action/single/closed_place.py)先查看测得的目的地。如果夹爪挡住了开口，就尝试换视角，再用新图核对。计算出落点后，还要由[放置检查](../../tools/verification/common/place_check.py)判断实际结果。

[函数索引](../README.md) · [规划工具](../../tools/planning/README.md)
