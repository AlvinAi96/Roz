"""单题在线策略。独立模型会话与仿真通过逐段请求和观测同步。"""
import base64
import json
import queue
import threading
from pathlib import Path

import numpy as np
from PIL import Image

from roz.agent.provider import ProductClient
from .base import CAMERAS, public_observation
from .motion import parse
from .geometry import measure,flange,shift

MODEL = dict(model="gpt-6.3-astra", model_reasoning_effort="medium")
TOOL = dict(name="robot", type="function", description="读取三路图像或执行一段双臂控制并返回新观测。",
            inputSchema=dict(type="object", properties={
                "goal": {"type":"string"}, "program":{"type":"string"}},
                required=["goal","program"], additionalProperties=False))
BASE = """你控制仿真双臂，仅可调用 robot。首次 program="[]" 观察。之后每次 program 为一个 JSON 对象字符串，描述单个绝对运动目标。可用 left、right 表示 [x,y,z,qw,qx,qy,qz]，单位米，世界系 z向上，四元数单位化。left_grip 和 right_grip 单独表示夹爪开度指令，1全开0闭合。字段均可省略，未指定的臂和夹爪保持。仅等待用 {"hold":4}，1到20步。goal 用简短文字说明动作目标。
规划器执行关节路径，每次最多20步，超出的部分丢弃。partial 先看实测再决定下一步。plan_rejected 或 path_rejected 表示整段未执行，应改变目标或朝向。手臂到达后才会下发夹爪命令。jaw_deferred 表示未达到闭合或释放要求。不要假设已动作。error_mm_deg 是距原目标的毫米和角度误差。ee_joint_state 是夹爪指令反馈，fingers_m 是两指关节实测值，结合三路图像确认物体是否随手移动。先接近再抓取并试提，精细接触时小幅移动。每次按头、左腕、右腕顺序提供图片。只依据本次观测行动，收到 closed 后仅回复结束。若认为已经全部完成，先验证释放后状态、归位并再次检查，再正常结束。没有来自物体的真值或得分反馈。
位置统一为两指夹持面中心，无需再加工具偏移。工具局部+x指向指尖，局部y是开合轴。世界+x向右，+y向桌里，桌面z约0.765，指面深15毫米，竖直抓平物时中心约z=0.773。俯抓四元数[0.5,-0.5,0.5,0.5]，此时沿世界x开合。家姿与剩余仿真步数每次提供。
可以单独请求像素测量，无需动作，program 示例 {"measure":[[[0,320,240],0.765],[[0,300,222],[1,240,260]]]}。每项用[相机号,u,v]和假设的高度z（米），或两个视角同一物理点的像素三角定位。编号0头1左腕2右腕，640x480左上为原点。返回xyz米及射线偏差。点对应错误或高度猜错会产生误差。首次精确接触前先测量，底部用桌面高度，顶部不能用桌面高度。需要时移动空闲腕获得视角。
先在无障碍区张爪、转向、对准，再沿工具轴直进，两指从物体两侧通过，勿横扫直立物。靠近接触时每次只移几毫米。夹持后先小幅试提，通过实测指距和相对运动核实。保持容器直立直到出口对准目标。对需保持状态的机构，缓慢压到位，短暂停留，沿不带动机构的方向退出触点，再抬手。对比退出前后视图，遮挡时换视角确认。规划失败先拆分平移与转动。避免重复无效动作，留足归位步数。"""
class MeteredClient(ProductClient):
    """保留逐次用量以便和最终累计回执对账。"""
    def read(self, deadline):
        event = super().read(deadline)
        if event.get("method") in ("error","turn/completed","item/tool/call","thread/tokenUsage/updated"):
            print(__import__("time").ctime(), event["method"], flush=True)
        if event.get("method") == "error":
            from roz.agent.provider import describe_turn_error
            params=event.get("params",{})
            print("provider",describe_turn_error(params.get("error")),"retry",params.get("willRetry"),flush=True)
        if event.get("method") == "thread/tokenUsage/updated":
            usage = event["params"]["tokenUsage"]
            self.events.append(usage)
            with self.log.open("a") as f:
                print(json.dumps(usage), file=f)
        return event


class Planner:
    def __init__(self, instruction, root):
        self.root = Path(root)
        self.instruction = instruction
        self.frames, self.actions = queue.Queue(), queue.Queue()
        self.thread = None
        self.closed = threading.Event()
        self.index = 0

    def reset(self):
        if self.thread is not None:
            raise RuntimeError("不允许重启策略")

    def update_obs(self, obs):
        self.frames.put(dict(**public_observation(obs),feedback=obs["feedback"],fingers=obs["fingers"],cal=obs["cal"],remaining=obs["remaining"]))
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def get_action(self):
        actions = self.actions.get(timeout=360)
        if not actions:
            raise RuntimeError("策略已停止，无可执行动作")
        return actions

    def on_trial_end(self, _):
        self.closed.set()
        self.frames.put(None)
        if self.thread:
            self.thread.join(timeout=90)
            if self.thread.is_alive():
                raise TimeoutError("策略未封存")

    def _run(self):
        client = MeteredClient(model_config=MODEL)
        client.events = []
        client.log = self.root / "usage.jsonl"
        result = {"status":"interrupted"}
        try:
            client.open()
            result = client.run(self.instruction, BASE, [TOOL], self._handle, timeout=1800)
        finally:
            # 只有已执行过动作且模型正常收尾时，才允许宿主执行终局检查。
            normal = (result.get("status") == "completed" and not result.get("protocol_violation")
                      and not result.get("error") and not result.get("provider_error")
                      and self.index >= 2 and not self.closed.is_set())
            self.actions.put({"finish": True} if normal else None)
            result["usage_events"] = client.events
            (self.root / "receipt.json").write_text(json.dumps(result, ensure_ascii=False))
            client.close()

    def _handle(self, name, args):
        def reply(data, images=(), ok=True):
            text = dict(type="inputText", text=json.dumps(data, ensure_ascii=False))
            return dict(success=ok, contentItems=[text, *images]), data

        if self.closed.is_set():
            return reply({"closed":True})
        try:
            program = json.loads(args["program"])
            if not self.index and program != []:
                raise ValueError("先用 [] 观察")
            if program != []:
                if isinstance(program,dict) and set(program)=={"measure"}:
                    return reply(dict(frame=self.index,measurements=measure(self.cal,program["measure"])))
                actions = flange(parse(program))
                with (self.root / "segments.jsonl").open("a") as f:
                    print(json.dumps(dict(frame=self.index, goal=args["goal"], actions=actions)), file=f)
                self.actions.put(actions)
        except (ValueError, TypeError, KeyError, OverflowError):
            return reply({"error":"程序校验失败，未执行"}, ok=False)
        if not self.index or program != []:
            obs = self.frames.get(timeout=180)
            if obs is None:
                return reply({"closed":True})
            self.index += 1
            self.feedback=obs["feedback"]
            self.fingers=obs["fingers"]
            self.cal=obs["cal"]
            self.remaining=obs["remaining"]
            self.state={k:shift(v) if k.endswith("_pose") else v.tolist() for k,v in obs["state"].items()}
            if self.index==1:self.home=self.state
            with (self.root/"cal.jsonl").open("a") as f:print(json.dumps(self.cal),file=f)
            for cam in CAMERAS:
                Image.fromarray(obs["vision"][cam]["color"]).save(self.root / f"{self.index}-{cam}.png")
        images = []
        for cam in CAMERAS:
            raw = (self.root / f"{self.index}-{cam}.png").read_bytes()
            images.append(dict(type="inputImage", imageUrl="data:image/png;base64,"+base64.b64encode(raw).decode()))
        return reply(dict(frame=self.index, home=self.home,remaining=self.remaining,state=self.state,feedback=self.feedback,fingers_m=self.fingers), images)
