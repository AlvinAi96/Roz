# roz {"id":"observe-motion","goal":"观察轻量环境中一步动作的变化","estimated_actions":1}
# 交给 roz exec 执行。工具由受限解释器提供。
before = observe()["observation"]
step([0.01, 0, 0, -1])
after = observe()["observation"]
result = [before["steps"], after["steps"]]
