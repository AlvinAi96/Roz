"""只使用夹爪编码器和末端位姿报告开合动作，不推断物体是否被抓住。"""


def width(observation):
    """平行夹爪两指分别以相反方向运动。"""
    fingers = observation.get("gripper_qpos")
    if not fingers or len(fingers) != 2 or observation.get("gripper_model") != "PandaGripper":
        return None
    return abs(fingers[0] - fingers[1])


def gripper(session, command, max_steps=16):
    """保持原关节目标，执行开合直至宽度稳定或用尽动作上限。"""
    if command not in ("open", "close") or type(max_steps) is not int or not 1 <= max_steps <= 100:
        raise ValueError("需要 open 或 close，步数范围 1 到 100")
    observation = session.access.observation(session.backend.observe(), session.meta["instruction"])
    start = observation.get("joints")
    if width(observation) is None or observation.get("controller") != "JOINT_POSITION" or not start:
        return dict(status="UNKNOWN", actual_steps=0, reason="需要关节控制和双指编码器")
    session.guard(max_steps)
    before = session.actions
    widths = []
    settled = False
    for _ in range(max_steps):
        action = session.backend.joint_action(start, -1 if command == "open" else 1)
        observation = session.step(action)["observation"]
        widths.append(width(observation))
        # 初始静止几帧不能证明命令生效。闭合时即使有非零开度也可能已停止。
        if len(widths) >= 10 and max(widths[-4:]) - min(widths[-4:]) < 0.0005:
            settled = command == "close" or widths[-1] >= 0.075
            if settled:
                break
    result = dict(
        status="PASS" if settled else "UNKNOWN",
        command=command,
        reason="夹爪开度已稳定，尚未验证抓取" if settled else "达到开合步数上限，未确认稳定",
        actual_steps=session.actions - before,
        actual=observation,
        opening_m=widths[-1],
        widths_m=widths,
        joint_error_rad=max(abs(a - b) for a, b in zip(start, observation["joints"], strict=True)),
        budget=session.budget(),
    )
    result["evidence_event"] = session.event("gripper_motion", result=result)["id"]
    return result
