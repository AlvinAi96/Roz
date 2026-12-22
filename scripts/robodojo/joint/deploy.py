"""双臂策略桥。只传感知、机器人反馈和当前指令的执行情况。"""
import json,os
from pathlib import Path
from .base import claim_episode,public_observation
from .motion import Motion
from .geometry import calibration

def eval_one_episode(TASK_ENV,model_client):
    d=Path(os.environ["ROZ_DOJO_EPISODE_DIR"])
    claim_episode(d)
    TASK_ENV.action_type="joint"
    model_client.call(func_name="reset")
    m=Motion(TASK_ENV)
    info=None
    frame=0
    executed=0
    obs=None
    with (d/"execution.jsonl").open("x") as out:
        while not TASK_ENV.is_episode_end():
            if obs is None or info["executed"]:
                obs=public_observation(TASK_ENV.get_obs())
            frame+=1
            model_client.call(func_name="update_obs",obs=dict(**obs,feedback=info,fingers=m.fingers(),cal=calibration(TASK_ENV),remaining=int(TASK_ENV.step_lim-executed)))
            cmd=model_client.call(func_name="get_action")
            if cmd == {"finish": True}:
                if not executed:
                    raise RuntimeError("尚未执行动作")
                (d/"policy.finished").write_text(str(frame))
                break
            log=[]
            info=m.execute(cmd,obs["state"],log)
            executed+=info["executed"]
            print(json.dumps(dict(frame=frame,command=cmd,report=info,steps=log)),file=out,flush=True)
    model_client.call(func_name="trial_end")
