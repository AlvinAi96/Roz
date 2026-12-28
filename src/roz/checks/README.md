# 运行时检查

## 模块职责

模型提出动作后，Roz 先检查这次请求能不能执行。运动途中如果发现异常，Roz 还会决定是否停下。

例如夹爪移动需要 6 步，但只剩 5 步可用。系统会拒绝这次移动，告诉模型还剩 5 步。模型可以改用更短的动作。

想知道物体有没有抓稳、放对，请看[抓放检查工具](../tools/verification/README.md)。

## 从哪里读

| 文件或目录 | 负责做什么 |
|---|---|
| [common](common/README.md) | 检查工具权限、剩余步数、截止时间和模型连接。 |
| [registry.py](registry.py) | 核对各基准要求启用的检查，确认所需数据可用。 |
| [schema.py](schema.py) | 定义检查结果，区分模型能看到的提示和程序保留的记录。 |
| [__main__.py](__main__.py) | 读取默认配置，生成本页。 |

## 看到检查结果后怎么办

- **请求被拒绝**　这一次没有执行。根据提示调整后可以再试。
- **动作中途停止**　已经执行的部分仍然有效。先读最新位置和画面，再决定怎么动。
- **检查被跳过**　没有得到判断结果，需要时单独检查。
- **无法启动或任务暂停**　先查配置、时间或连接。断线前的动作可能已经执行，不要直接重发。

## 各基准还要检查什么

| 基准 | 遇到这种情况时看这里 |
|---|---|
| [LIBERO-PRO](../benchmarks/libero/checks/README.md) | 程序还在运动，抓取检查被跳过。 |
| [RoboTwin](../benchmarks/robotwin/checks/README.md) | 手臂偏离路径，或下降时可能挤压物体。 |
| [RoboDojo](../benchmarks/robodojo/checks/README.md) | 场景、种子或执行次数与计划不符。 |
| [BEHAVIOR](../benchmarks/behavior/checks/README.md) | 还没取得第一张图，移动请求被拒绝。 |

## 按事件码查询

点击一项，查看触发条件、适用基准和下一步。暂停原因只保存在运行记录中。

<details>
<summary><code>ACCESS_DENIED</code>　请求未获本会话授权</summary>

- 适用范围　[全部基准](common/README.md)，请求前
- 系统处理　拒绝这次请求（`REJECT_REQUEST`）
- 模型提示　从当前允许的操作中重新选择。另返回 `available`
- 检查依据　操作白名单，读取 `allowed`, `requested`

</details>

<details>
<summary><code>ACCESS_CONFIG_CONFLICT</code>　评测权限冲突或必需检查不可用</summary>

- 适用范围　[全部基准](common/README.md)，启动
- 系统处理　不启动任务（`BLOCK_START`）
- 模型提示　仅记录在运行端
- 检查依据　权限与配置，读取 `authorization`

</details>

<details>
<summary><code>REQUEST_TOO_LONG</code>　请求步数大于扣除预留的可用步数</summary>

- 适用范围　[libero、robotwin、robodojo](common/README.md)，动作前
- 系统处理　拒绝这次请求（`REJECT_REQUEST`）
- 模型提示　缩短动作后再提交。另返回 `available_steps`
- 检查依据　可计步的整段请求，读取 `steps`, `remaining`, `reserve`

</details>

<details>
<summary><code>DEADLINE_REACHED</code>　剩余时间小于或等于零</summary>

- 适用范围　[全部基准](common/README.md)，请求和派发前
- 系统处理　暂停任务（`PAUSE_TASK`）
- 模型提示　仅记录在运行端
- 检查依据　回合时钟，读取 `seconds_remaining`

</details>

<details>
<summary><code>STREAM_LOST</code>　未收到回合终态时连接关闭</summary>

- 适用范围　[全部基准](common/README.md)，模型收发
- 系统处理　暂停任务（`PAUSE_TASK`）
- 模型提示　仅记录在运行端
- 检查依据　在线会话，读取 `terminal_received`, `call_id`, `receipt`

</details>

<details>
<summary><code>NOT_CHECKED</code>　视觉程序请求独立诊断</summary>

- 适用范围　[libero](../benchmarks/libero/checks/README.md)，程序内
- 系统处理　跳过这项检查（`SKIP_DIAGNOSTIC`）
- 模型提示　请在程序结束后按画面需要单独调用诊断
- 检查依据　视觉诊断，读取 `visual_execution`, `requested`

</details>

<details>
<summary><code>TRACKING_ERROR</code>　任一臂误差超过 35 mm 或 20°</summary>

- 适用范围　[robotwin](../benchmarks/robotwin/checks/README.md)，每个路点后
- 系统处理　停止当前动作段（`STOP_SEGMENT`）
- 模型提示　结合新画面和实测位姿重新规划。另返回 `arm`、`error_mm`、`error_deg`、`executed_steps`
- 检查依据　双臂运动，读取 `arm`, `error_mm`, `error_deg`, `executed_steps`

</details>

<details>
<summary><code>DESCENT_CLEARANCE</code>　原路点的累计下降量超过两帧深度估算的可见间隙</summary>

- 适用范围　[robotwin](../benchmarks/robotwin/checks/README.md)，下发下降路点前
- 系统处理　停止当前动作段（`STOP_SEGMENT`）
- 模型提示　保持闭爪，复查对齐和支撑，再决定调整、松开或小步接触。另返回 `arm`、`clearance_mm`、`drop_mm`、`executed_steps`
- 检查依据　闭爪多步平移，读取 `arm`, `clearance_mm`, `drop_mm`, `executed_steps`

</details>

<details>
<summary><code>VISIBLE_WRIST_PATH</code>　连续两次采样均有多个可见点落在腕部内部</summary>

- 适用范围　[robotwin](../benchmarks/robotwin/checks/README.md)，空爪移动前
- 系统处理　停止当前动作段（`STOP_SEGMENT`）
- 模型提示　腕部路径与当前可见表面重叠。未移动，换接近方向或用较高的中转点，再核对画面。另返回 `arm`、`waypoint`、`wrist_xyz`、`executed_steps`
- 检查依据　张爪路径，读取 `arm`, `waypoint`, `wrist_xyz`, `executed_steps`

</details>

<details>
<summary><code>VISIBLE_FINGER_SWEEP</code>　指尖可能横扫两指之间的可见表面，沿接近轴换路后仍有风险</summary>

- 适用范围　[robotwin](../benchmarks/robotwin/checks/README.md)，张爪接近前
- 系统处理　停止当前动作段（`STOP_SEGMENT`）
- 模型提示　指尖可能撞到目标，未移动。换接近方向或重新定位。另返回 `arm`、`waypoint`、`via_xyz`、`executed_steps`
- 检查依据　指尖路径，读取 `arm`, `waypoint`, `via_xyz`, `executed_steps`

</details>

<details>
<summary><code>SCENE_MISMATCH</code>　非单次执行、种子或布局不符</summary>

- 适用范围　[robodojo](../benchmarks/robodojo/checks/README.md)，首次启动
- 系统处理　不启动任务（`BLOCK_START`）
- 模型提示　仅记录在运行端
- 检查依据　场景守卫，读取 `index`, `seed`, `envs`, `count`, `seeds`, `layout`

</details>

<details>
<summary><code>OBSERVE_FIRST</code>　没有观测时请求非空操作</summary>

- 适用范围　[behavior](../benchmarks/behavior/checks/README.md)，请求前
- 系统处理　拒绝这次请求（`REJECT_REQUEST`）
- 模型提示　先用 observe 获取当前画面
- 检查依据　robot.program，读取 `has_observation`, `program`

</details>

## 查看或修改默认规则

在仓库根目录执行。

```bash
# 让 Python 优先加载当前分支的源码。
export PYTHONPATH=src:.

# 列出 RoboTwin 默认启用的工具和运行时检查。
python -m roz.benchmarks robotwin

# 修改检查规则后，按四套基准的默认配置重新生成本页。
python -m roz.checks --write
```

[新增检查](../../../docs/development/check-standard.md) · [测试用例](../../../tests/benchmarks/test_checks.py) · [源码导航](../README.md)
