"""只在运行结束后展示原生判定摘要。"""

import sqlite3

from roz.records.database import terminal_status


def terminal_summary(root, finished):
    """只给查看器返回状态，不转发私有判定的原始证据。"""
    unavailable = {"available": False, "status": "NOT_CHECKED"}
    if not finished:
        return unavailable
    try:
        status = terminal_status(root)
        if status not in (
            "PASS",
            "FAIL",
            "UNKNOWN",
            "NOT_CHECKED",
        ):
            return unavailable
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
        return unavailable
    return {
        "available": True,
        "sealed": True,
        "status": status,
        "scope": "Terminal native predicate after host completion; not a full-object containment or long-term stability certificate",
    }
