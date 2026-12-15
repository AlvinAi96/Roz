# roz {"goal":"将蓝罐放入篮子并用松爪后两帧确认","estimated_actions":930,"timeout_s":900,"preconditions":[],"postconditions":[{"kind":"place_check"}]}
def require_pass(reply):
    assert_true(reply["status"] == "PASS")
    return reply


def detect(target, camera="agentview"):
    frame = capture(camera, 512)
    items = require_pass(measure(frame["obs_id"], target))["candidates"]
    assert_true(len(items) == 1)
    return items[0]["candidate_id"]


def reidentify(lifted, destination):
    # 转移后标签可能被手指遮挡。只接受符合原先“可见表面相对手的位置”的唯一同类候选。
    shot = capture("agentview", 512)
    items = require_pass(measure(shot["obs_id"], "can"))["candidates"]
    selected = None
    for item in items:
        if item["quality"]["usable_3d"]:
            squared = 0
            for i in range(3):
                predicted = lifted["point"][i] + destination["position"][i] - lifted["eef"][i]
                squared = squared + (item["visible_reference"][i] - predicted) ** 2
            if squared <= 0.025**2:
                assert_true(selected is None)
                selected = item["candidate_id"]
    assert_true(selected is not None)
    return selected


def grasps():
    return require_pass(grasp_candidates(detect("blue can")))["candidates"]


def move(plan, steps):
    return require_pass(execute(require_pass(plan)["plan_id"], steps))


def approach():
    # 先比较各方向，选通过预检且航点最少的一条，不固定朝向。
    best = None
    for g in grasps():
        plan = plan_motion(g["approach_pose"], preview_grasp=g["grasp_pose"])
        if plan["status"] == "PASS":
            if best is None or len(plan["waypoints"]) < best[0]:
                best = [len(plan["waypoints"]), plan, g["yaw_deg"]]
    assert_true(best is not None)
    move(best[1], 280)
    return best[2]


def descend(yaw):
    # 到达接近位姿后重新测量。新障碍会阻止下降。
    for g in grasps():
        if g["yaw_deg"] == yaw:
            move(plan_motion(g["grasp_pose"]), 210)
            return g["approach_pose"]
    assert_true(False)


def over(rim, up, offset):
    x, y, z = rim["center_base_m"]
    return {
        "frame": "base",
        "position": [x, y, z + offset],
        "quaternion_wxyz": up["quaternion_wxyz"],
    }


require_pass(gripper("open"))
angle = approach()
up = descend(angle)
require_pass(gripper("close"))
before = detect("blue can")
move(plan_motion(up, before), 250)
after = detect("blue can")
lift = require_pass(check_grasp(before, after))
rim = require_pass(basket_opening(detect("basket")))
assert_true(min(rim["inner_half_m"]) > lift["observations"][1]["opening"] / 2 + 0.01)
destination = over(rim, up, 0.10)
move(plan_motion(destination, after), 270)
held = reidentify(lift["observations"][1], destination)
rim = require_pass(basket_opening(detect("basket")))
move(plan_motion(over(rim, up, 0.055), held), 120)
require_pass(gripper("open", 20))
# 腕部图像只能看到盖面。可见部分与抓起的物体是否同一，仍需终局独立判定。
first = detect("can lid", "robot0_eye_in_hand")
require_pass(gripper("open", 20))
second = detect("can lid", "robot0_eye_in_hand")
result = check_place(first, second, detect("basket"))
