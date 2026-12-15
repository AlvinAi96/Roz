# 学习策略执行工具

第五类工具 `execute_learned_policy` 接入带权重的有界闭环控制器。当前类型为
**离线最小二乘训练的目标条件笛卡尔控制器**，只接受显式数值目标。自然语言指令
作为可见注释记录，模型不理解语言、没有视觉编码器；这是学习策略执行链路，
不是 VLA，也不证明它在复杂任务中优于传统方法。

安装可选依赖 `pip install -e '.[learning]'`。核心环境不装 NumPy 仍可启动和
使用其余工具；没有注册策略时请求返回 UNKNOWN、不会动作。

```sh
# 独立开发 smoke：生成标明来源的合成教师样本，CPU 拟合，执行并验证小范围到位
PYTHONPATH=src python examples/learned_probe.py --backend tabletop --run runs/learned-fixture
# 本机原生环境：同一示例改为 --backend robosuite-lift

roz policy fit --dataset DATA.json --out VERSIONED_MODEL.json --id reach-v1 --backend robosuite-lift
roz policy inspect --file VERSIONED_MODEL.json
roz host --backend robosuite-lift --run runs/learned-host --learned-policy VERSIONED_MODEL.json
```

数据格式为 `{ "source": "来源和限制", "examples": [...] }`。每行包含
`error_xyz`（世界坐标 goal-eef，三维米制误差）、`gripper`（[-1,1] 目标），
`action`（完整后端控制向量）。训练需至少 10 行、满秩的五列特征；训练拟合误差
与墙钟时间会记录。模型 artifact 是纯 JSON，无 pickle/任意代码加载，包含数据
SHA-256、权重、训练域、控制单位、本体绑定、模型 id 和内容校验。操作者仍需
检查数据与模型适用性；自报来源不是训练真实性证明。

当前支持 tabletop 四维动作，以及注册的 Robosuite OSC_POSE 七维动作。
不支持 JOINT_POSITION；即使某个关节后端动作维数也为 7，也不会因此被误接受。
注册多个兼容后端表示操作者声明适用，并不证明这些本体都已验证。

生成片段可调用：

```python
result = execute_learned_policy(
    'reach-v1', '移动到提供的小范围目标',
    goal=[0.0, 0.0, 1.02], gripper=-1, max_steps=60, tolerance=.006)
```

必须根据实际观测给出目标，示例坐标不是通用任务目标。宿主在每步读取当前本体
状态、形成特征、预测动作、检查有限值/维度/动作范围，再通过统一 step 派发。
输入超出逐坐标记录的训练误差范围返回 UNKNOWN；真正越界输出会拒绝，只有机器舍入误差可
饱和。完整步数上限在动作前检查并保护预留，所有步骤与失败照常计费。停止条件
由宿主 eef_at 检查建立，Python 返回值或模型自述不构成任务成功。

训练域是观测误差的逐坐标包围盒，不是统计覆盖或泛化置信保证；单侧样本不会授权
反方向外推。域和模型身份也会出现在 task_context 中。初态已经满足 eef 目标时
可零步返回，此时不会保证夹爪目标；夹持仍需单独执行并检查。

这个工具是有界原始闭环控制，不是碰撞规划证书。训练域和动作范围也不是通用
安全性保证；复杂环境仍先使用感知/规划，追踪失败后需重新观察和决策。仅仿真，
不支持真实机器人。当前模型无循环隐藏状态，恢复检查点不退还模型推理次数和
动作费用；有状态策略尚未接入。

配置时将模型复制到运行目录并固定 SHA；每次使用前后校验，评测结束也核验。
正式 spec 可声明 `learned_policies: ["MODEL.json"]`，冻结模型副本并校验 NumPy
包树；试验宿主只注册固定副本。修改运行内副本会使协议无效。经验可引用该工具
结果，携带权重与推理/动作事件证据；控制器到位 PASS 不提升为任务 PASS。

本地推理输入/输出、耗时、模型身份、停止检查均存事件；report 和调试页分别
展示本地推理与外部模型调用。外部 API 费用为自报数据；本地硬件计费未知。
模型训练时间按唯一模型版本列出，是声明/记录信息，不能自动补齐外部开发成本。

原生 smoke 已实际通过：CPU 拟合合成教师标签，2 段程序、21 次控制调用，其中
15 步开夹爪/稳定、6 次学习策略推理并到位；最终 Lift 任务 FAIL，因为没有尝试
抓方块。原生测试还验证相同检查点重放的关节状态一致（1e-10）、推理和动作计数
不退款。该证据只验证执行合同，不是学习效果或机器人任务成功率。
