# RoboTwin 双臂开发入口

只在独立的 RoboTwin 根目录运行。环境、安装和任务范围见[开发记录](../../docs/dual-arm.md)。

- `__main__.py` 接收任务名、全新输出目录和种子，通过 Roz ProductClient 开启临时会话，记录模型回执、图像和原生结论。
- `backend.py` 加载 Aloha-AgileX、Clean 配置和双臂 qpos 时间参数化器。单臂 CLI 不导入这里的模块。
- `control.py` 使用 RGB-D、标定和本体状态，将左右目标合为一条 14 维关节命令。先检查整段，再执行。省略某侧就保留该侧目标。
- `kinematics.py` 从 URDF 构造正运动学链，数值求解竖直夹取姿态。无碰撞保证，运动失败后必须根据新观测重新判断。

在 RoboTwin 根目录执行 `python -m roz_dual grab_roller /tmp/roz-roller-01` 会调用在线模型并消耗额度。仅仿真。查看 `events.jsonl`、PNG、`agent.json` 和 `result.json`。启动或推理异常保留 UNKNOWN，不自动重试。单元测试见 `tests/test_dual.py`。
