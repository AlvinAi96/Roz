"""LIBERO-PRO 的单臂动作预算、设备和信息权限。"""

FIELDS = {"information_access", "quota_policy", "failure_checkpoints", "device"}
LIMITS = {"actions", "reserve", "calls", "seconds"}


def validate(cfg, path):
    limits = cfg["limits"]
    if type(cfg["failure_checkpoints"]) is not bool:
        raise ValueError(f"{path} failure_checkpoints 必须是布尔值")
    if limits["reserve"] >= limits["actions"]:
        raise ValueError(f"{path} 保留步数须少于动作上限")
    if limits["calls"] > 128:
        raise ValueError(f"{path} 调用上限不得超过本地宿主容量 128")
    if cfg["information_access"] != {"sensors": "rgbd"}:
        raise ValueError(f"{path} 固定评测只允许 RGB-D 传感器")
