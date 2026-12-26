"""只使用夹爪编码器和末端位姿报告开合动作，不推断物体是否被抓住。"""


def width(observation):
    """平行夹爪两指分别以相反方向运动。"""
    fingers = observation.get("gripper_qpos")
    if not fingers or len(fingers) != 2 or observation.get("gripper_model") != "PandaGripper":
        return None
    return abs(fingers[0] - fingers[1])


def gripper(session, command, max_steps=16, opening_m=None):
    """保持原关节目标，执行开合直至宽度稳定或用尽动作上限。"""
    if (
        command not in ("open", "close", "preset")
        or type(max_steps) is not int
        or not 1 <= max_steps <= 100
    ):
        raise ValueError("需要 open、close 或 preset，步数范围 1 到 100")
    if command != "preset" and opening_m is not None:
        raise ValueError("目标开度仅用于 preset")
    observation = session.access.observation(session.backend.observe(), session.meta["instruction"])
    start = observation.get("joints")
    if width(observation) is None or observation.get("controller") != "JOINT_POSITION" or not start:
        return dict(status="UNKNOWN", actual_steps=0, reason="需要关节控制和双指编码器")
    if command == "preset":
        return preset(session, observation, opening_m, max_steps)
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
    visual = getattr(session, "visual_execution", False)
    result = dict(
        status="PASS" if settled or visual else "UNKNOWN",
        command=command,
        reason="夹爪开度已稳定，尚未验证抓取" if settled else "达到开合步数上限，未确认稳定",
        actual_steps=session.actions - before,
        actual=observation,
        opening_m=widths[-1],
        widths_m=widths,
        joint_error_rad=max(abs(a - b) for a, b in zip(start, observation["joints"], strict=True)),
        budget=session.budget(),
    )
    if visual:
        result["settling_status"] = "PASS" if settled else "UNKNOWN"
        result["reason"] = "夹爪开合指令已执行，根据动作后画面判断"
    result["evidence_event"] = session.event("gripper_motion", result=result)["id"]
    return result


def preset(session, observation, opening_m, max_steps):
    """在自由空间逐次调整开度，每次等待编码器稳定后再决定是否继续。"""
    from math import isfinite

    from roz.tools.perception.common.target_identity import maximum_gripper_opening

    maximum = maximum_gripper_opening(session)
    if maximum is None:
        return dict(status="UNKNOWN", actual_steps=0, reason="缺少夹爪最大开度标定")
    if (
        type(opening_m) not in (float, int)
        or not isfinite(opening_m)
        or not 0.008 <= opening_m <= maximum - 0.006
    ):
        raise ValueError("preset 需要夹爪标定范围内的中间开度（米）")
    session.guard(max_steps)
    start = observation["joints"]
    before = session.actions
    widths = [width(observation)]
    while abs(widths[-1] - opening_m) > 0.006 and len(widths) + 6 <= max_steps:
        prior = widths[-1]
        pulse = 1 if prior > opening_m else -1
        for control in (pulse, 0, 0, 0, 0, 0, 0):
            observation = session.step(session.backend.joint_action(start, control))["observation"]
            widths.append(width(observation))
        if abs(widths[-1] - prior) < 0.001:
            break
    reached = abs(widths[-1] - opening_m) <= 0.006
    result = dict(
        status="PASS" if reached else "UNKNOWN",
        command="preset",
        target_opening_m=opening_m,
        opening_m=widths[-1],
        widths_m=widths,
        actual_steps=session.actions - before,
        actual=observation,
        budget=session.budget(),
        joint_error_rad=max(abs(a - b) for a, b in zip(start, observation["joints"], strict=True)),
        reason="已达到预设开度" if reached else "开度未达到目标，请核对当前现场",
    )
    result["evidence_event"] = session.event("gripper_motion", result=result)["id"]
    return result
