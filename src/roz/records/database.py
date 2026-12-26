"""一轮任务一个 SQLite 数据库。所有写入由持有环境的宿主串行提交。"""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA = """
PRAGMA user_version=2;
CREATE TABLE run (
    id TEXT PRIMARY KEY, backend TEXT NOT NULL, phase TEXT NOT NULL, seed INTEGER,
    config_json TEXT NOT NULL, terminal_status TEXT, execution_status TEXT
);
CREATE TABLE branches (
    id TEXT PRIMARY KEY, parent TEXT REFERENCES branches(id), checkpoint TEXT,
    restored_from TEXT REFERENCES branches(id), created_event INTEGER
);
CREATE TABLE segments (
    number INTEGER PRIMARY KEY, branch TEXT NOT NULL REFERENCES branches(id),
    stage TEXT NOT NULL, start_event INTEGER NOT NULL, end_event INTEGER,
    directory TEXT NOT NULL, program_status TEXT, subtask_status TEXT
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY, time TEXT NOT NULL, kind TEXT NOT NULL,
    branch TEXT NOT NULL REFERENCES branches(id), env_step INTEGER NOT NULL,
    segment_no INTEGER REFERENCES segments(number), call_id TEXT, obs_id TEXT,
    payload_json TEXT NOT NULL
);
CREATE TABLE calls (
    call_id TEXT PRIMARY KEY, tool TEXT NOT NULL, start_event INTEGER NOT NULL,
    end_event INTEGER, status TEXT NOT NULL
);
CREATE TABLE observations (
    obs_id TEXT PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id),
    camera TEXT NOT NULL, rgb TEXT NOT NULL, depth TEXT, calibration TEXT NOT NULL
);
CREATE TABLE check_observations (
    event_id INTEGER NOT NULL REFERENCES events(id),
    obs_id TEXT NOT NULL REFERENCES observations(obs_id),
    candidate_id TEXT NOT NULL, role TEXT NOT NULL,
    PRIMARY KEY(event_id,role)
);
CREATE INDEX checks_by_observation ON check_observations(obs_id);
CREATE TABLE checkpoints (
    id TEXT PRIMARY KEY, branch TEXT NOT NULL REFERENCES branches(id),
    event_id INTEGER NOT NULL REFERENCES events(id), label TEXT, path TEXT NOT NULL
);
CREATE INDEX events_by_call ON events(call_id);
CREATE INDEX events_by_observation ON events(obs_id);
CREATE INDEX events_by_stage ON events(branch,segment_no,id);
INSERT INTO branches(id) VALUES ('main');
"""


@contextmanager
def connection(path, *, readonly=False):
    """查询端禁止隐式创建空库。短事务结束即关闭，封存时无需额外日志文件。"""
    uri = Path(path).resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db


def journal_events(path):
    """按事件编号回放，保留原始 JSON 字段供旧版查看器使用。"""
    with connection(path, readonly=True) as db:
        rows = db.execute("SELECT id,payload_json FROM events ORDER BY id")
        values = []
        for expected, (number, payload) in enumerate(rows, 1):
            event = json.loads(payload)
            if number != expected or event["id"] != number:
                raise ValueError("事件编号断裂")
            values.append(event)
        return values


def recovery_checks(path, branch, checkpoint):
    """读取待离开分支的近期视觉失败，返回已公开的短摘要。"""
    with connection(path, readonly=True) as db:
        rows = db.execute(
            """
            SELECT id, kind, payload_json FROM events
            WHERE branch = ? AND kind IN ('grasp_check', 'place_check')
              AND id > COALESCE((SELECT event_id FROM checkpoints WHERE id = ? AND branch = ?), 0)
            ORDER BY id DESC
            """,
            (branch, checkpoint, branch),
        )
        checks = []
        for number, kind, payload in rows:
            result = json.loads(payload)["result"]
            if result["status"] not in ("FAIL", "UNKNOWN"):
                continue
            checks.append(
                {
                    "evidence_event": number,
                    "kind": kind,
                    "status": result["status"],
                    "outcome": result["outcome"],
                    "reason": result["reason"],
                    "observation_ids": [item["obs_id"] for item in result["observations"]],
                }
            )
            if len(checks) == 4:
                break
    return checks[::-1]


def terminal_status(root):
    """仅供终局报表读取。旧运行目录仍可读取私有判定文件。"""
    path = Path(root) / "private/terminal-grade.json"
    grade = json.loads(path.read_text())
    if grade.get("sealed") is not True:
        raise ValueError("缺少封存标记")
    status = grade["check"]["status"]
    index = Path(root) / "run.sqlite"
    if index.exists():
        with connection(index, readonly=True) as db:
            row = db.execute("SELECT terminal_status FROM run").fetchone()
        if not row or row[0] != status:
            raise ValueError("终局文件与运行库判定不一致")
    return status


class RunDatabase:
    def __init__(self, root):
        self.path = Path(root) / "run.sqlite"
        # 排他创建，避免并发启动的第二个宿主覆盖证据。
        self.path.touch(mode=0o600, exist_ok=False)
        with connection(self.path) as db:
            db.executescript(SCHEMA)

    def metadata(self, relative, value, encoded):
        """更新实际配置、初态来源和封存结果。公开事件不附带私有初态或分数。"""
        with connection(self.path) as db:
            if relative == "run.json":
                db.execute(
                    """INSERT INTO run(id,backend,phase,seed,config_json) VALUES(?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET config_json=excluded.config_json,
                    seed=coalesce(excluded.seed,run.seed)""",
                    (value["run_id"], value["backend"], value["phase"], value.get("seed"), encoded),
                )
            elif relative == "private/provenance.json":
                db.execute("UPDATE run SET seed=?", (value["seed"],))
            elif relative == "private/terminal-grade.json" and value.get("sealed") is True:
                db.execute("UPDATE run SET terminal_status=?", (value["check"]["status"],))

    def append(self, event, encoded):
        """事件和相关分支、脚本、观测索引在同一事务内生效。"""
        number, kind, branch = event["id"], event["kind"], event["branch"]
        segment = event.get("segment_no")
        call = event.get("call_id")
        capture = event.get("capture", {})
        observation = (
            event.get("obs_id")
            or capture.get("obs_id")
            or event.get("measurement", {}).get("capture_id")
        )
        with connection(self.path) as db:
            if kind == "branch_started":
                db.execute(
                    "INSERT INTO branches VALUES (?,?,?,?,?)",
                    (branch, event["source_branch"], event["checkpoint"], event["parent"], number),
                )
            if kind == "segment_started":
                db.execute(
                    "INSERT INTO segments(number,branch,stage,start_event,directory) VALUES(?,?,?,?,?)",
                    (segment, branch, event["segment"], number, str(Path(event["request"]).parent)),
                )
            db.execute(
                "INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    number,
                    event["time"],
                    kind,
                    branch,
                    event.get("env_step", 0),
                    segment,
                    call,
                    observation,
                    encoded,
                ),
            )
            if kind == "call_started":
                # 如果宿主在动作期间中断，未收到完成事件的调用必须保持结果未知。
                db.execute(
                    "INSERT INTO calls VALUES (?,?,?,NULL,'RESULT_UNKNOWN')",
                    (call, event["tool"], number),
                )
            elif kind in ("call_finished", "call_failed"):
                db.execute(
                    "UPDATE calls SET end_event=?,status=? WHERE call_id=?",
                    (number, event.get("code", "OK"), call),
                )
            elif kind == "rgbd_capture":
                paths = capture["artifacts"]
                db.execute(
                    "INSERT INTO observations VALUES(?,?,?,?,?,?)",
                    (
                        observation,
                        number,
                        capture["camera"],
                        paths["rgb"],
                        paths.get("depth"),
                        paths["calibration"],
                    ),
                )
            elif kind in ("grasp_check", "place_check", "target_identity"):
                # 一个结果可以引用同一帧中的多个候选。保留各自的角色和候选编号。
                if kind == "grasp_check":
                    roles = ("before", "after", "lifted")
                elif kind == "target_identity":
                    roles = ("reference", "current")
                else:
                    request = event["result"].get("requested", {})
                    roles = (
                        "first",
                        "after",
                        "destination" if request.get("reference_id") else "basket",
                    )
                for role, sample in zip(roles, event["result"]["observations"]):
                    db.execute(
                        "INSERT INTO check_observations VALUES (?,?,?,?)",
                        (number, sample["obs_id"], sample["candidate_id"], role),
                    )
            elif kind == "checkpoint":
                cid = event["checkpoint"]
                db.execute(
                    "INSERT INTO checkpoints VALUES(?,?,?,?,?)",
                    (cid, branch, number, event.get("label"), f"checkpoints/{cid}.json"),
                )
            elif kind == "segment_finished":
                db.execute(
                    "UPDATE segments SET end_event=?,program_status=?,subtask_status=? WHERE number=?",
                    (number, event["program"]["status"], event["subtask"]["status"], segment),
                )
            elif kind == "run_finished":
                db.execute("UPDATE run SET execution_status=?", (event["execution_status"],))
