"""把用户提供的受限 Python 文件与可选的阶段声明组合成一次程序请求。"""

import json
from pathlib import Path


def read_program(path):
    """首行可写 # roz 加 JSON。没有检查条件时只记录程序结果，子任务保持未检查。"""
    source = Path(path).read_text(encoding="utf-8")
    if not source.strip():
        raise ValueError("程序文件为空")
    first = source.splitlines()[0]
    meta = json.loads(first[6:]) if first.startswith("# roz ") else {}
    if not isinstance(meta, dict) or set(meta) - {
        "id",
        "goal",
        "estimated_actions",
        "preconditions",
        "postconditions",
        "timeout_s",
    }:
        raise ValueError("程序首行的阶段声明含未知字段")
    return {
        "id": Path(path).stem,
        "goal": Path(path).stem,
        "estimated_actions": 0,
        "preconditions": [],
        "postconditions": [{"kind": "not_declared"}],
        **meta,
        "code": source,
    }
