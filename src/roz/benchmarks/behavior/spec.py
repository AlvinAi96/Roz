"""BEHAVIOR 分开登记开发实例与计分实例。"""

FIELDS = {"seeds", "smoke_seed"}
LIMITS = {"seconds", "calls", "host_seconds", "steps"}


def validate(cfg, path):
    seeds, smoke = cfg["seeds"], cfg["smoke_seed"]
    if (
        not isinstance(seeds, list)
        or not seeds
        or any(type(s) is not int or s < 1 for s in [*seeds, smoke])
        or len(set(seeds)) != len(seeds)
        or smoke in seeds
    ):
        raise ValueError(f"{path} 正式种子必须唯一，不能与自检种子重叠")
