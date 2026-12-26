# 在线策略执行

[接口与验证规范](../../../../docs/development/policy-standard.md) · [适配器](../../benchmarks/README.md) · [上级](../README.md)

[images.py](images.py) 只编码适配器交来的可见画面。三个双臂入口使用同一套无损 PNG 编码，压缩级别 1，保持原分辨率和像素。可选源文件和内联内容共用一份字节。更改后核对相机顺序、补发、新帧替换、落盘摘要和实际发送计数。

从各基准创建 Policy 的地方读起。[入口](__init__.py)按会话模式声明 robot，检查请求，逐次扣减原生操作预算。Interface 由适配器提供，prepare 只验证和转换，stop 只读公开回执。批量限于已登记的查询。控制器继续负责参数范围、动作步数与停止条件。LIBERO-PRO 沿用 [RobotBroker](../../agent/codex.py) 和原有程序令牌。

[program.py](program.py) 用独立进程运行共享的受限 AST 解释器。只将 call 绑定到当前会话，父进程逐次校验。段间不保留变量，拒绝后不继续执行后续动作。不可把控制器日志、环境对象或评分回传给子进程。

按 Policy.requests 与 Policy.used 分开记账。前者包括计划和被拒请求，后者按提交给控制器的每一项计数。临近两种上限或请求先耗尽时，外层回执提供 policy_budget。原生控制步预算保持独立。回放从请求号和操作号恢复两种计数。

适配器可在 Interface.display_fields 登记仅供展示压缩的本体字段。单次调用和程序附回的末次本体状态显示到小数点后六位。若 result 原样返回末次回执，按相同规则展示。程序内部读数、自定义结果、原始记录和动作参数保持原精度。不要登记状态码、阈值或证据编号。首次观察必须成功且包含画面，失败回执附图也不能解锁后续动作。

[replay.py](replay.py) 只接受本地回执。示例 `python -m roz.runtime.policy.replay RUN 3`，数字取自 policy-events.jsonl 中 execute 行的 request。改程序时可以加 `--code proposed.py`。验证用 `python -m unittest discover -s tests -p test_hybrid.py`，涉及控制器时再跑对应原生测试和全套。
