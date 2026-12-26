"""RoboDojo 的动作和图像等待时间受上游连接时限约束。"""

FIELDS = set()
LIMITS = {"seconds", "calls", "host_seconds", "action_wait", "frame_wait"}


def validate(cfg, path):
    # 上游 WebSocket 每次请求 390 秒，留 30 秒传输和停机。
    if cfg["limits"]["action_wait"] > 360:
        raise ValueError(f"{path} action_wait 不能超过 360 秒")
