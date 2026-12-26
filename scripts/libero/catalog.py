"""固定套件、任务编号和发布初态的一对一关系。"""

import re

COUNT = 40


def cases(tasks, run, read):
    single = tasks["cases"]
    if any(
        len({case[key] for case in single}) != len(single)
        for key in ("id", "backend", "source_group")
    ):
        raise ValueError("LIBERO-PRO 任务重复")
    if any(
        not re.fullmatch(r"(spatial|object|goal|long)-[0-9]{2}-[0-9]{2}", row["id"])
        or row["id"].split("-")[-1] != str(row["seed"]).zfill(2)
        for row in single
    ):
        raise ValueError("LIBERO-PRO 编号与种子不符")
    return [(case["id"], case["seed"]) for case in single]
