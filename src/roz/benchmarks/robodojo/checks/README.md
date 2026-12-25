# RoboDojo 单次场景守卫

[配置](../README.md) · [判据](scene.py) · [宿主入口](../../../../../scripts/robodojo/guard.py)

guard.once 在原始取种函数前核对 idx、eval_seed、num_envs、max_count，调用后核对返回种子和场景文件名。仅宿主可见这些字段。策略不能挑选布局、调整初态或补跑。

- 输入 (0, 0, 1, 1)，返回 [0]，文件名符合 `<task>_0.json`，首次独占创建 layout.json 后允许启动。
- 种子为 1、缺失布局、重复执行或 layout.json 已存在时触发 SCENE_MISMATCH。阻止启动，在 ROZ_DOJO_EPISODE_DIR 下检查 scene-rejected.jsonl 的 expected 和 actual。保留旧的 layout.json 和拒绝证据。

动作侧另由 Planner._handle 检查 hold。可用步数取剩余预算与当前单段上限 20 中较小值。只剩 3 步时提交 hold=4 会被拒绝，不进动作队列。轨迹规划仍遵循原有分段协议。

用 test_checks.py 验证正常启动、重复拒绝和动作队列。修改后检查 sensor_policy.json 摘要及 `python scripts/robodojo/run.py check`。此命令仅核对当前文件和历史归档。
