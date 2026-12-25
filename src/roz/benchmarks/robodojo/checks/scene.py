"""种子和布局仅用于宿主校验，不可进入在线工具输入。"""

from roz.checks.schema import Disposition, Rule

RULE = Rule(
    "SCENE_MISMATCH",
    "首次启动",
    "场景守卫",
    ("index", "seed", "envs", "count", "seeds", "layout"),
    "非单次执行、种子或布局不符",
    "BLOCK_START",
    Disposition.PAUSE,
)


def initial(index, seed, envs, count):
    values = (index, seed, envs, count)
    if any(isinstance(value, bool) for value in values) or values != (0, 0, 1, 1):
        return RULE.event(expected=[0, 0, 1, 1], actual=[index, seed, envs, count])
    return None


def layout(seeds, filename, task):
    expected = task + "_0.json"
    if seeds != [0] or filename != expected:
        return RULE.event(expected=[[0], expected], actual=[seeds, filename])
    return None
