# RoboDojo 双臂控制程序

[planner.py](planner.py) 将每次新观测的三路 RGB 交给 [inline_png](../../../runtime/policy/images.py)。重看仅复用内存中的当前帧，下一次动作整体换帧。落盘图片只供审计。改动后用 test_robodojo_interruptions.py 核对顺序、像素、补发和取消。

[自动检查](../checks/README.md)　hold 请求在入队前核对剩余步数。

[本基准注册与技能](../README.md) · [信息接入检查](../../../../../docs/development/information-access.md)

[复现入口](../../../../../scripts/robodojo/README.md) · [扩展规范](../../../../../docs/development/extension-guide.md)

[deploy.py](deploy.py) 在首次观测和实际动作后取新图，取图前由 [base.py](base.py) 检查相机同步。零步沿用原观测。渲染配置和耗时只进宿主日志。

[planner.py](planner.py) 区分正常终局和异常取消。等待动作或观测超时调用 abort，唤醒等待的线程。关闭与动作入队共用一把锁，动作解析后必须重新核对关闭状态和截止时间。正常终局仍留出封存机会。检查 [中断诊断](../../../../../scripts/robodojo/incident.py) 时结合 host.json、receipt.json、超时标记和日志，不能把临时断流当作已终止。

从 [planner.py](planner.py) 的 Policy、INTERFACE 和 Planner._handle 开始。像素测量看 [geometry.py](geometry.py)，动作解析与执行看 [motion.py](motion.py)。只在本协议内增加字段。双臂共享算法先核对位姿、夹爪和反馈含义。

例如首次观察传 `{"command":"observe","payload":{}}`，检查头部和双腕图像。新增动作时同时更新参数检查、模型说明和这里的例子。测试省略一臂时保持、非法目标不下发、partial 后读取实测状态、jaw_deferred 时不宣称夹爪已动作。修改部署内容时核对 [deploy.yml](deploy.yml) 与上级复现说明。
