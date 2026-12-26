# RoboTwin 双臂执行

[安装和回放](../../scripts/robotwin/README.md) · [模型接口](../roz/benchmarks/robotwin/adapter.py) · [操作说明](../roz/benchmarks/robotwin/SKILL.md)

## 一次调用怎么走

| 入口 | 职责 |
|---|---|
| [__main__.py](__main__.py) | 初始化场景，调用模型，分派请求，记录动作与回执 |
| [backend.py](backend.py) | 读取相机和本体数据，提交双臂关节命令，隔离原生评分 |
| [vision.py](vision.py) 和 [objects.py](objects.py) | 处理可见几何和分割候选。遮挡或深度不足时返回不确定 |
| [kinematics.py](kinematics.py) 和 [control.py](control.py) | 从实测关节位置求解双臂路点，同步下发并核对跟踪误差 |
| [completion.py](completion.py) | 结束前供模型复核一次。复核占调用预算，本身不发送动作 |

从标定的头部相机开始。像素向右、向下为正，位置以米计，坐标轴依次向右、向前、向上。模型提交左右臂目标。动作前先用 `preview` 检查可达性，动作后核对两臂反馈和新图。仅在双手均已闭合时允许交接释放。

## 结束与判分

- 模型有 480 秒。外层请求和内部操作各限 32 次。环境另有控制步上限。
- 禁用原生成功触发的提前返回。击铃、按闹钟和按订书机需要瞬时接触证据，独立裁判只记录接触，不改变动作，也不回传策略。
- 模型正常结束后由 `score_final` 结算。缺正常回执记 `UNKNOWN`。程序返回成功和环境判分分别保存。

## 修改和排查

新增操作同步改[基准声明](../roz/benchmarks/robotwin/README.md)、适配器、分派和测试。共用动作放在[多臂工具](../roz/tools/action/multi/README.md)。

用 `events.jsonl` 对照下发顺序和关节反馈，`agent.json` 核对模型调用，`result.json` 核对初态与终局。运行 [test_robotwin_release.py](../../tests/test_robotwin_release.py) 后，再在独立目录离线回放。
