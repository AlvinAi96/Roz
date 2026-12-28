"""单个运行目录中的事件、文件和 SQLite 索引。"""

import hashlib
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from roz.records.database import RunDatabase, journal_events
from roz.records.redaction import redact


def dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temp.write_text(dumps(value), encoding="utf-8")
    os.replace(temp, path)


def digest(value):
    raw = json.dumps(value, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def evaluator_metadata(path):
    """Merge private scenario provenance only for offline split/evidence auditing."""
    path = Path(path)
    meta = json.loads(path.read_text())
    private = path.parent / "private/provenance.json"
    if private.is_file():
        provenance = json.loads(private.read_text())
        if provenance.get("backend") != meta.get("backend") or (
            "seed" in meta and meta["seed"] != provenance.get("seed")
        ):
            raise ValueError("private provenance does not match public run metadata")
        meta = {**meta, **provenance}
    return meta


def _legacy_events(path):
    """Read intact events after hard termination; only a torn final line is ignored.

    Interior corruption is always an error. The input is never repaired/rewritten.
    """
    raw = Path(path).read_bytes()
    lines = raw.splitlines(keepends=True)
    result = []
    for i, line in enumerate(lines):
        try:
            result.append(json.loads(line))
        except (json.JSONDecodeError, UnicodeDecodeError):
            if i == len(lines) - 1 and not line.endswith(b"\n"):
                return result, True
            raise
    return result, False


def read_events(path):
    """以 SQLite 为准，校验 JSONL 导出。兼容旧目录与中断时的末行残缺。"""
    path = Path(path)
    database = path.with_name("run.sqlite")
    if not database.exists():
        return _legacy_events(path)
    # 先读取导出，再获取数据库快照。写入顺序相反，避免并发读取看到未来的导出行。
    lines, torn = _legacy_events(path) if path.exists() else ([], True)
    events = journal_events(database)
    if len(lines) > len(events) or lines != events[: len(lines)]:
        raise ValueError("导出日志与 SQLite 记录不一致")
    return events, torn or len(lines) != len(events)


class Records:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if (self.root / "run.json").exists() or (self.root / "run.sqlite").exists():
            raise ValueError("run directory already exists; use a new directory (no silent reset)")
        self.database = RunDatabase(self.root)
        for name in ("artifacts/segments", "checkpoints", "artifacts/frames"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.sequence = 0

    def event(self, kind, branch, **data):
        with self.lock:
            entry = {
                "id": self.sequence + 1,
                "time": datetime.now(timezone.utc).isoformat(),
                "kind": kind,
                "branch": branch,
                **data,
            }
            # SQLite 索引与 JSONL 导出必须指向同一份记录。
            entry = redact(entry)
            encoded = dumps(entry)
            self.database.append(entry, encoded)
            self.sequence = entry["id"]
            with (self.root / "events.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(encoded + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            return entry

    def artifact(self, relative, value):
        # 只在这里处理运行摘要和工具异常。快照、程序源码还要供恢复和证据校验使用。
        if relative in ("run.json", "state.json", "progress.json", "private/tool-error.json"):
            value = redact(value)
        atomic_json(self.root / relative, value)
        if relative in ("run.json", "private/provenance.json", "private/terminal-grade.json"):
            with self.lock:
                self.database.metadata(relative, value, dumps(value))

    def frame(self, backend):
        content = backend.frame()
        if content is None:
            return None
        relative = f"artifacts/frames/{time.time_ns()}.png"
        (self.root / relative).write_bytes(content)
        return relative
