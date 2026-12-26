# roz {"goal":"在单卡上核对真实分割、VLA和仿真渲染共存","estimated_actions":310,"timeout_s":600}
context = task_context()
action_size = observe()["observation"]["action_dim"]
step([0.0] * (action_size - 1) + [-1.0], 10)
segments = []
for _ in range(6):
    frame = capture("agentview", 512)
    measurement = measure(frame["obs_id"], "basket")
    assert_true(measurement["status"] == "PASS")
    motion = run_vla(context["instruction"], max_steps=50)
    assert_true(motion["status"] == "PASS" and motion["actual_steps"] == 50)
    segments = segments + [[len(measurement["candidates"]), motion["obs_id"]]]
result = segments
