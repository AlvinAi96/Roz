"""各基准写完终局后，提取回放页需要的字段。不导入仿真器或重新判分。"""

import hashlib
import json
import math

from roz.records.redaction import redact


def read(root, filename):
    path = root / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"请使用已结束的单个回合目录，需包含 {filename}")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(f"{filename} 不是有效的运行记录")
    return data


def text(value):
    return value if isinstance(value, str) else None


def number(value):
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return value


def completed(root):
    result = read(root, "result.json")
    if result.get("status") != "completed":
        raise ValueError("本次运行未正常结束，暂不展示终局")
    return result


def verdict(result):
    if type(result.get("success")) is not bool:
        raise ValueError("缺少原始判分")
    return "PASS" if result["success"] else "FAIL"


def robotwin(root):
    result = completed(root)
    status = result.get("native")
    if status not in ("PASS", "FAIL", "UNKNOWN"):
        raise ValueError("缺少 RoboTwin 的原生判定")
    return dict(
        backend="RoboTwin",
        task=text(result.get("task")),
        seed=number(result.get("seed")),
        instruction=text(result.get("instruction")),
        status=status,
        steps=number(result.get("steps")),
        wall_s=number(result.get("elapsed_s")),
    )


def robodojo(root):
    # 成绩来自复核文件。绝不跟随其中的录像路径或仿真目录。
    result = read(root, "verified.json")
    return dict(
        backend="RoboDojo",
        cameras=["头部", "左腕", "右腕"],
        task=text(result.get("task")),
        layout=number(result.get("layout_id")),
        status=verdict(result),
        score=number(result.get("score")),
        steps=number(result.get("steps")),
        wall_s=number(result.get("seconds")),
    )


def behavior(root):
    result = completed(root)
    case = result.get("case")
    if not isinstance(case, dict):
        raise ValueError("缺少 BEHAVIOR 回合信息")
    # 只取与终局摘要匹配的指令，不向网页提供 reset 中的场景与目标提示。
    instruction = None
    reset = root / "reset.json"
    files = result.get("files")
    if isinstance(files, dict) and not reset.is_symlink() and reset.is_file():
        raw = reset.read_bytes()
        if hashlib.sha256(raw).hexdigest() == files.get("reset.json"):
            instruction = text(json.loads(raw).get("language"))
    return dict(
        backend="BEHAVIOR",
        cameras=["头部", "左腕", "右腕"],
        instruction=instruction,
        task=text(case.get("task")),
        seed=number(case.get("seed")),
        status=verdict(result),
        steps=number(result.get("steps")),
        wall_s=number(result.get("wall_s")),
    )


_READERS = {"robotwin": robotwin, "robodojo": robodojo, "behavior": behavior}


def outcome(root, benchmark):
    reader = _READERS.get(benchmark)
    if reader is None:
        raise ValueError("此记录需要包含 run.json 的 Roz 运行目录")
    return redact(reader(root))
