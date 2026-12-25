"""Roz 的 R1 Pro 工具。策略只接收 RGB-D 的测量结果、图像与本体状态。"""

import base64
import io
import json

import numpy as np
from PIL import Image
from cap_harness.geometry import pose_to_matrix

CAMERAS = ("head", "left_wrist", "right_wrist")
ARMS = {"left": "primary", "right": "secondary"}
BASE = """只用 robot 工具完成当前移动抓取任务。每次提供简短 goal 和一个 JSON 字符串 program，第一步必须为 {}。
图像依次为头、左腕、右腕，512×512 像素。使用 {"pixels":[[相机序号,u,v],...]} 以深度反投影指定可见点，最多 32 个，序号从 0 开始。可用 {"box":[序号,u1,v1,u2,v2]} 统计矩形内点云的分位数，注意背景污染。
odom 右手坐标系，米和弧度，底盘位姿仅按已发指令推算，受阻和打滑会引入误差，请用图像复核。初始底盘中心为原点，+x 前方，+y 左方，+z 向上。仅物理夹持，无辅助吸附。没有场景避障或导航地图，先观察通道，分段短移并核对实际位移。底盘绝对导航 {"base":[x,y,yaw]}，旋转时保留 x,y。{"torso":[四个关节目标]} 或 {"torso":"reset"}。先观察，根据画面转向搜索，在目标附近留出操作空间，移动后重新测量。
{"left":[x,y,z,qw,qx,qy,qz]} 或 {"right":[...]} 规划执行左或右臂末端链节的绝对位姿，规划器可能联动躯干。{"left":1} 张开左夹爪，{"left":0} 闭合，右臂同理。根据测量和手腕画面先对准、靠近再闭合，确认夹持后抬升，保持物体。失败后重新观察，避免重复相同命令。只根据实际反馈判断是否完成，最后回复简短结论。"""
TOOL = dict(
    name="robot",
    type="function",
    description="测量当前画面或执行单个移动操作并返回观测。",
    inputSchema=dict(
        type="object",
        properties={"goal": {"type": "string"}, "program": {"type": "string"}},
        required=["goal", "program"],
        additionalProperties=False,
    ),
)


def vector(value, n):
    if (
        not isinstance(value, list)
        or len(value) != n
        or any(type(x) not in (int, float) for x in value)
    ):
        raise ValueError("向量格式错误")
    a = np.asarray(value, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError("非有限目标")
    return a


def pixels(camera, xy):
    """深度图缺测点保留为空值，不用后台物体位置补齐。"""
    z = camera.depth_m[xy[:, 1], xy[:, 0]]
    rays = np.c_[xy, np.ones(len(z))] @ np.linalg.inv(camera.intrinsics).T
    transform = pose_to_matrix(camera.camera_pose)
    p = (rays * z[:, None]) @ transform[:3, :3].T + transform[:3, 3]
    p[~np.isfinite(z) | (z <= 0)] = np.nan
    return p


def measure(obs, key, value):
    if key == "pixels":
        if not isinstance(value, list) or not 1 <= len(value) <= 32:
            raise ValueError("点数无效")
        targets = value
    else:
        targets = [value]
    result = []
    for target in targets:
        i, *coords = vector(target, 3 if key == "pixels" else 5)
        if i not in (0, 1, 2) or any(v != int(v) or not 0 <= v < 512 for v in coords):
            raise ValueError("相机或像素超界")
        cam = obs.cameras[CAMERAS[int(i)]]
        x, y, *end = map(int, coords)
        if end:
            if x > end[0] or y > end[1]:
                raise ValueError("矩形顺序错误")
            xy = np.mgrid[x : end[0] + 1 : 2, y : end[1] + 1 : 2].reshape(2, -1).T
            pts = pixels(cam, xy)
            valid = pts[np.isfinite(pts).all(axis=1)]
            return {
                "valid": len(valid),
                "p10_50_90": np.percentile(valid, [10, 50, 90], axis=0).round(4).tolist()
                if len(valid)
                else [],
            }
        p = pixels(cam, np.array([[x, y]]))[0]
        result.append(p.round(4).tolist() if np.isfinite(p).all() else None)
    return {"xyz": result}


def command(robot, key, value):
    """每次只提交一个动作，非法输入在触碰执行接口前拒绝。"""
    if key == "base":
        x, y, yaw = vector(value, 3)
        if abs(x) > 20 or abs(y) > 20 or abs(yaw) > 2 * np.pi:
            raise ValueError("底盘目标超界")
        return lambda: robot.navigate_to_pose(float(x), float(y), float(yaw))
    if key == "torso":
        if value == "reset":
            return robot.reset_torso
        target = vector(value, 4)
        return lambda: robot.move_torso(target)
    if key not in ARMS:
        raise ValueError("未知工具字段")
    arm = ARMS[key]
    if type(value) in (float, int) and value in (0, 1):
        return lambda: robot.set_gripper(float(value), arm=arm)
    a = vector(value, 7)
    if abs(np.linalg.norm(a[3:]) - 1) > 0.01:
        raise ValueError("四元数未归一化")
    from cap_harness.contracts import Pose

    pose = Pose(position=a[:3], quaternion_wxyz=a[3:] / np.linalg.norm(a[3:]), frame="odom")

    def move():
        plan = robot.planner().plan_to_pose(robot.get_robot_state(), pose, arm=arm)
        return robot.execute_trajectory(plan.trajectory) if plan.ok else plan

    return move


class Bridge:
    def __init__(self, robot, observer, root):
        self.robot, self.observer, self.root = robot, observer, root
        self.obs = None
        self.calls = 0

    def state(self):
        obs = self.obs
        body = obs.robot_state
        data = dict(
            base=list(map(float, self.robot.get_base_pose())),
            torso=self.robot.robot.get_joint_positions()
            .detach()
            .cpu()
            .numpy()[self.robot.layout.trunk]
            .round(5)
            .tolist(),
            step=self.observer.count,
        )
        for label, arm in ARMS.items():
            pose = body.end_effector_poses[arm]
            data[label] = dict(
                eef=np.r_[pose.position, pose.quaternion_wxyz].round(5).tolist(),
                opening=float(body.gripper_positions[arm]),
            )
        return data

    def handle(self, name, args):
        if self.observer.error:
            raise RuntimeError("宿主记录中断")

        def reply(data, imgs=(), ok=True):
            return dict(
                success=ok,
                contentItems=[
                    dict(type="inputText", text=json.dumps(data, allow_nan=False)),
                    *imgs,
                ],
            ), data

        try:
            op = json.loads(args["program"])
            if not isinstance(op, dict) or len(op) > 1 or (self.obs is None and op):
                raise ValueError("首先观察，每轮最多一个操作")
            key, value = next(iter(op.items()), ("observe", None))
            if key in ("pixels", "box"):
                return reply(measure(self.obs, key, value))
            action = command(self.robot, key, value) if op else None
        except (KeyError, TypeError, ValueError, OverflowError):
            return reply(
                {"error": "参数无效，未执行。检查坐标、关节、动作格式和首次观测。"}, ok=False
            )
        self.calls += 1
        before = self.observer.count
        request = dict(seq=self.calls, goal=args["goal"], program=op, start=before)
        with (self.root / "commands.jsonl").open("a") as f:
            print(json.dumps(request, ensure_ascii=False), file=f, flush=True)
        res = action() if action else None
        self.obs = self.robot.get_observation()
        data = self.state()
        data.update(executed=self.observer.count - before, accepted=res is None or bool(res.ok))
        if res is not None and not res.ok:
            # 仅宿主保留规划器原始错误。规划器可能在消息中附加场景实体名。
            error = getattr(res, "error", None)
            message = str(getattr(error, "message", ""))
            with (self.root / "motion_errors.jsonl").open("a") as f:
                print(json.dumps({"seq": self.calls, "error": str(error)}), file=f)
            if "cuRobo raised" in message or "exception_type" in getattr(error, "details", {}):
                self.observer.error = "planner exception"
                raise RuntimeError(self.observer.error)
            data["reason"] = "无可行路径或未到达目标，请检查当前位姿、方向、操作距离和关节范围。"
        images = []
        for cam in CAMERAS:
            buf = io.BytesIO()
            Image.fromarray(self.obs.cameras[cam].rgb).save(buf, format="PNG")
            images.append(
                dict(
                    type="inputImage",
                    imageUrl="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
                )
            )
        return reply(data, images)
