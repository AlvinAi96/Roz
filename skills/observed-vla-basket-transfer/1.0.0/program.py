# roz {"goal":"基于当前篮口观测分段调用并交还本地 VLA","estimated_actions":310,"timeout_s":480}
def handoff(instruction):
    stages = []
    for stage in range(6):
        before = capture("agentview", 512)
        basket = measure(before["obs_id"], "basket")
        if basket["status"] != "PASS" or len(basket["candidates"]) != 1:
            return {"status": "UNKNOWN", "reason": "本段未确认唯一容器", "stages": stages}
        if not basket["candidates"][0]["quality"]["usable_3d"]:
            return {"status": "UNKNOWN", "reason": "本段容器深度不足", "stages": stages}
        motion = run_vla(instruction, max_steps=50)
        if motion["status"] != "PASS" or motion["actual_steps"] != 50 or not motion["obs_id"]:
            return {"status": "UNKNOWN", "reason": "本段未可靠交还新观测", "stages": stages}
        stages = stages + [{
            "stage": stage + 1,
            "before_obs": before["obs_id"],
            "basket_event": basket["evidence_event"],
            "after_obs": motion["obs_id"],
            "actions": motion["actual_steps"],
        }]
    return {"status": "PASS", "stages": stages}


n = observe()["observation"]["action_dim"]
step([0.0] * (n - 1) + [-1.0], 10)
result = handoff(task_context()["instruction"])
