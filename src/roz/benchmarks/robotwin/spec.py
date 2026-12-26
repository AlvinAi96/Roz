"""RoboTwin 的模型调用次数与起始种子。"""

FIELDS = {"start_seed"}
LIMITS = {"seconds", "calls"}


def validate(cfg, path):
    if type(cfg["start_seed"]) is not int or cfg["start_seed"] < 0:
        raise ValueError(f"{path} start_seed 需要非负整数")
