# 同一子任务里的工具调用和程序

[扩展规范](extension-guide.md) · [信息接入检查](information-access.md) · [运行层](../src/roz/runtime/policy/README.md)

一次调用的粒度由模型决定。首帧识别目标后，独立量测可合并。后续决策若只依赖数值回执，可在受限程序里连续执行。是否抓住、物体是否随动、遮挡后是否仍是原目标等需要看图的问题，先结束程序，交回模型复核。程序内拿不到图像字节。

## 模式和入口

运行前设置 ROZ_POLICY_MODE。用 `python -m roz.benchmarks` 核对各基准的实际声明。不要向模型同时提供底层旧入口。

|模式|查询与动作|
|---|---|
|hybrid（默认）|单次 tool、批量只读 batch、短程序 execute 可在同一任务交替使用|
|tool_only|禁用模型源码。单臂动作仍走带估步的 execute，由宿主生成一个已授权调用|
|code_only|查询与动作写进程序，保留观察、计划与会话控制|

共用 robot(command,payload)。observe 请求首帧，plan 记录阶段，finish 请求结束。RoboTwin 允许封存前要求补看一帧。终局以宿主独立判分为准。模型主动正常结束和显式调用 finish 分开核查。

|基准|操作对象与执行边界|
|---|---|
|LIBERO-PRO|保留 RobotBroker、阶段 id、预计步数、程序令牌和原生检查点。tool 用 name 和 arguments，execute 用 segment，程序内为受限命名函数。|
|RoboTwin|用 op 指定操作。跟踪超差、释放受阻等立即交回模型。|
|RoboDojo|同一双臂目标可同步提交。规划拒绝、部分执行、夹爪延迟均截断程序。|
|BEHAVIOR|每次 call 只含一个键。导航后应先核对新画面，拒绝动作后中止。|

后三套的 batch 用 calls 列表，最多六项。execute 用 goal 和 code，每段最多六次 call。每次都走原适配器，读公开 JSON，扣实际操作预算。模型在段末只收到最近一组有图的回执。程序返回 result，发生中断时检查 last 和 calls。例子仅演示在 RoboTwin 读取画面中的像素，坐标由模型根据当前画面选取。

```json
{"command":"execute","payload":{"goal":"检查可见点","code":"result=call({'op':'measure','pixels':[[100,100]]})"}}
```

## 扩展与验证

1. 在目标 profile、adapter 和专属 Skill 登记。核对当前臂型、传感器和授权。新增只读项需显式加入批量白名单，动作不得加入。保留原生校验、时间和控制步上限。在主 Skill 只写通用决策原则。
2. 改动接口同步本页、对应目录 README、自动检查及测试。RoboDojo 同步策略摘要，BEHAVIOR 同步冻结源文件清单。确认实际下发次数、跨基准拒绝、超限截断、取消、观察后再行动与封存后拒绝。
3. 先离线回放再小批实测。后三套在运行目录记录 policy-events.jsonl 和 policy-frames，提交没有回执时不得重发。回放只允许相同操作或更短的相同前缀，不能判断新动作的效果。LIBERO-PRO 开发调试用原生检查点。宿主记录与旧解法不得给模型。
4. 对照固定环境、模型、初态、权限、预算和底层工具。区分模型请求、外层命令、内部操作和控制步，记录图像、完整时间、输入、缓存、输出和费用。保留失败与缺测。每套一题只能检查链路，正式比较需另行配对。
