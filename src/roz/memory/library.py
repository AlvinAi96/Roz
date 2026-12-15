"""保存和核对带实际证据的经验条目及已验证技能版本。"""

import copy
import errno
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from roz.records.store import atomic_json, digest, dumps


class EvidenceError(ValueError):
    pass


def file_hash(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def evidence_category(path):
    """新版证据集中在 artifacts，兼容历史快照中的相对路径。"""
    parts = path.parts
    if len(parts) > 1 and parts[0] == "artifacts":
        return parts[1]
    return parts[0] if parts else None


def source_file(root, relative):
    path = PurePosixPath(relative)
    if (
        path.is_absolute()
        or ".." in path.parts
        or not path.parts
        or evidence_category(path)
        not in (
            "segments",
            "frames",
            "checkpoints",
            "sensing",
            "planning",
            "model_calls",
            "learned_policies",
        )
    ):
        raise EvidenceError("invalid evidence artifact path")
    target = root.joinpath(*path.parts)
    if target.is_symlink() or root not in target.resolve().parents or not target.is_file():
        raise EvidenceError("missing or escaping evidence artifact: " + relative)
    return target


def strings_map(value, name):
    if not isinstance(value, dict) or any(
        not isinstance(k, str) or not k or not isinstance(v, str) or not v for k, v in value.items()
    ):
        raise ValueError(name + " must map nonempty string keys to nonempty string values")
    return dict(value)


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def collect_case(root, draft):
    root = Path(root).resolve()
    from roz.records.store import evaluator_metadata, read_events

    meta = evaluator_metadata(root / "run.json")
    if meta.get("phase") != "development":
        raise ValueError("only development runs may contribute cross-task experience")
    summary = draft.get("summary")
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 4000:
        raise ValueError("summary must contain 1..4000 characters")
    conditions = strings_map(draft.get("conditions", {}), "conditions")
    if "backend" in conditions and conditions["backend"] != meta["backend"]:
        raise ValueError("experience cannot assert a different source backend")
    conditions["backend"] = meta["backend"]
    applicability_scope = draft.get("scope", "backend")
    if applicability_scope not in ("backend", "robot_controller"):
        raise ValueError("unsupported experience applicability scope")
    if applicability_scope == "robot_controller":
        hardware = meta.get("robot_spec", {})
        required = {"robot", "controller", "gripper_model", "action_dim"}
        if not required <= hardware.keys():
            raise ValueError(
                "generic experience requires declared robot/controller/gripper/action dimensions"
            )
        conditions.pop("backend")
        for key in required:
            if key in conditions and conditions[key] != hardware[key]:
                raise ValueError("experience cannot override source hardware")
            conditions[key] = hardware[key]
    requested = draft.get("evidence_events")
    if (
        not isinstance(requested, list)
        or not 1 <= len(requested) <= 64
        or any(isinstance(i, bool) or not isinstance(i, int) or i < 1 for i in requested)
    ):
        raise ValueError("evidence_events must contain 1..64 positive event ids")
    requested = sorted(set(requested))
    events = {}
    previous = 0
    recorded, torn = read_events(root / "events.jsonl")
    if torn:
        raise EvidenceError("事件导出不完整，禁止提炼经验")
    for event in recorded:
        if not isinstance(event.get("id"), int) or event["id"] <= previous:
            raise EvidenceError("event ids must be strictly increasing")
        previous = event["id"]
        events[event["id"]] = event
    selected = set()
    pending = list(requested)
    while pending:
        event_id = pending.pop()
        if event_id in selected:
            continue
        if event_id not in events:
            raise EvidenceError("referenced evidence event does not exist")
        selected.add(event_id)
        if len(selected) > 4096:
            raise EvidenceError("evidence dependency limit exceeded")
        event = events[event_id]
        if event["kind"] == "model_call":
            saved = json.loads(source_file(root, event["artifact"]).read_text())
            if saved != event["call"] or digest(saved) != event["payload_hash"]:
                raise EvidenceError("model call artifact does not match recorded evidence")
        for obj in walk(event):
            for key in ("evidence_event", "capture_evidence_event", "measurement_event"):
                ref = obj.get(key)
                if isinstance(ref, int) and not isinstance(ref, bool):
                    pending.append(ref)
        if event["kind"] == "segment_finished":
            folder = event.get("artifacts", "")
            if not re.fullmatch(r"(?:artifacts/)?segments/[0-9]{3}", folder):
                raise EvidenceError("invalid segment artifact directory")
            request = json.loads(source_file(root, folder + "/request.json").read_text())
            program = source_file(root, folder + "/program.py").read_text()
            started = next(
                (
                    e
                    for e in events.values()
                    if e["kind"] == "segment_started"
                    and e.get("request") == folder + "/request.json"
                ),
                None,
            )
            if (
                started is None
                or request.get("code") != program
                or started.get("source_sha256") != digest(program)
            ):
                raise EvidenceError("segment source does not match recorded request/hash")
            saved = json.loads(source_file(root, folder + "/result.json").read_text())
            if any(event.get(key) != value for key, value in saved.items()):
                raise EvidenceError("segment result does not match event evidence")
            pending.append(started["id"])
    chosen = [events[i] for i in sorted(selected)]
    outcomes = []
    for event in chosen:
        verdicts = []
        kind = event["kind"]
        if kind == "segment_finished":
            verdicts = [
                ("program", event["program"]["status"]),
                ("subtask", event["subtask"]["status"]),
            ]
        elif kind == "check":
            verdicts = [(event["level"], event["check"]["status"])]
        elif kind == "segment_rejected":
            verdicts = [("program", "NOT_CHECKED")]
        elif kind in ("tool_failed", "action_error"):
            verdicts = [("call", "FAIL")]
        elif kind in ("ik_result", "motion_plan", "trajectory_execution", "grasp_candidates"):
            verdicts = [
                (
                    {"trajectory_execution": "trajectory", "grasp_candidates": "proposal"}.get(
                        kind, "planning"
                    ),
                    event["result"]["status"],
                )
            ]
        elif kind == "rgbd_measurement":
            verdicts = [("measurement", event["measurement"]["status"])]
        elif kind == "model_call":
            verdicts = [("model_call", event["call"]["status"])]
        elif kind == "learned_policy_finished":
            verdicts = [("learned_controller", event["result"]["status"])]
        for scope, status in verdicts:
            if status not in ("PASS", "FAIL", "UNKNOWN", "NOT_CHECKED"):
                raise EvidenceError("invalid source verdict")
            outcomes.append(
                {
                    "event": event["id"],
                    "scope": scope,
                    "status": status,
                    "branch": event["branch"],
                    "stage": event.get("segment"),
                }
            )
    if not outcomes:
        raise EvidenceError(
            "experience requires a host outcome, not just an observation or assertion"
        )
    files = {}
    artifact_kinds = {
        "segment_finished",
        "segment_started",
        "observation",
        "rgbd_capture",
        "rgbd_measurement",
        "grasp_candidates",
        "ik_result",
        "motion_plan",
        "trajectory_execution",
        "check",
        "action",
        "action_error",
        "model_call",
        "learned_policy_started",
        "learned_policy_finished",
    }
    for event in chosen:
        if event["kind"] not in artifact_kinds:
            continue
        for obj in walk(event):
            for key, value in obj.items():
                paths = []
                if key in ("frame", "request", "artifact") and isinstance(value, str):
                    paths = [value]
                elif key == "artifacts" and isinstance(value, dict):
                    paths = [v for v in value.values() if isinstance(v, str)]
                elif (
                    key == "artifacts"
                    and isinstance(value, str)
                    and re.fullmatch(r"(?:artifacts/)?segments/[0-9]{3}", value)
                ):
                    paths = [
                        value + "/" + name
                        for name in (
                            "program.py",
                            "request.json",
                            "result.json",
                            "stdout.txt",
                            "stderr.txt",
                        )
                    ]
                for relative in paths:
                    if not PurePosixPath(relative).parts:
                        raise EvidenceError("empty evidence artifact path")
                    if (
                        PurePosixPath(relative).is_absolute()
                        or ".." in PurePosixPath(relative).parts
                    ):
                        raise EvidenceError("escaping evidence artifact reference")
                    if evidence_category(PurePosixPath(relative)) not in (
                        "segments",
                        "frames",
                        "checkpoints",
                        "sensing",
                        "planning",
                        "model_calls",
                        "learned_policies",
                    ):
                        continue
                    path = source_file(root, relative)
                    actual = file_hash(path)
                    hashes = obj.get("sha256", {})
                    recorded = (
                        hashes.get(path.name)
                        if isinstance(hashes, dict)
                        else hashes
                        if isinstance(hashes, str)
                        else None
                    )
                    if recorded is not None and recorded != actual:
                        raise EvidenceError(
                            "artifact differs from its recorded checksum: " + relative
                        )
                    files[relative] = actual
    task_checks = [v for v in outcomes if v["scope"] == "task"]
    document = {
        "schema": 1,
        "summary": summary.strip(),
        "conditions": conditions,
        "applicability_scope": applicability_scope,
        "approach": draft.get("approach", ""),
        "possible_cause": draft.get("possible_cause", ""),
        "caveats": draft.get("caveats", ""),
        "content_kind": "agent interpretation; causal claims are not verified",
        "source": {
            "run_id": meta["run_id"],
            "backend": meta["backend"],
            "phase": meta["phase"],
            "instruction": meta["instruction"],
            "run_sha256": file_hash(root / "run.json"),
            "metadata": meta,
            "requested_events": requested,
        },
        "outcomes": outcomes,
        "selected_task_status": task_checks[-1]["status"] if task_checks else "NOT_CHECKED",
        "selected_task_check": task_checks[-1] if task_checks else None,
        "outcome_scope": "selected host events, not the source run final state or the current task",
        "evidence_events": chosen,
        "files": files,
    }
    for name in ("approach", "possible_cause", "caveats"):
        if not isinstance(document[name], str) or len(document[name]) > 8000:
            raise ValueError(name + " must be text of at most 8000 characters")
    document["id"] = "exp-" + digest(document)[:24]
    return document


def verify_bundle(bundle, expected_hash):
    bundle = Path(bundle)
    document = json.loads((bundle / "evidence.json").read_text())
    if digest(document) != expected_hash:
        raise EvidenceError("experience document checksum mismatch")
    for relative, expected in document["files"].items():
        path = source_file(bundle / "files", relative)
        if file_hash(path) != expected:
            raise EvidenceError("experience artifact checksum mismatch: " + relative)
    return document


class ExperienceStore:
    def __init__(self, path, readonly=False):
        self.path = Path(path).resolve()
        self.blobs = self.path.with_name(self.path.name + ".evidence")
        self.readonly = readonly
        if not readonly:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connect() as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, backend TEXT NOT NULL, created REAL NOT NULL, document_hash TEXT NOT NULL, document TEXT NOT NULL)"
                )

    @contextmanager
    def connect(self):
        if self.readonly:
            db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=10)
        else:
            db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, root, draft):
        if self.readonly:
            raise ValueError("experience store is read-only")
        root = Path(root).resolve()
        document = collect_case(root, draft)
        eid = document["id"]
        self.blobs.mkdir(parents=True, exist_ok=True)
        temporary = self.blobs / (".tmp-" + uuid.uuid4().hex)
        temporary.mkdir()
        try:
            for relative, expected in document["files"].items():
                path = source_file(root, relative)
                target = temporary / "files" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                if file_hash(target) != expected:
                    raise EvidenceError("source artifact changed during experience export")
            (temporary / "files").mkdir(exist_ok=True)
            atomic_json(temporary / "evidence.json", document)
            expected_hash = digest(document)
            verify_bundle(temporary, expected_hash)
            target = self.blobs / eid
            if target.exists():
                verify_bundle(target, expected_hash)
            else:
                try:
                    os.rename(temporary, target)
                except OSError as error:
                    if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                        raise
                    verify_bundle(target, expected_hash)
            with self.connect() as db:
                db.execute(
                    "INSERT OR IGNORE INTO cases VALUES (?,?,?,?,?)",
                    (
                        eid,
                        document["conditions"].get("backend", "*"),
                        time.time(),
                        expected_hash,
                        dumps(document),
                    ),
                )
            return {
                "id": eid,
                "document_hash": expected_hash,
                "selected_task_status": document["selected_task_status"],
                "outcomes": document["outcomes"],
                "evidence_event_count": len(document["evidence_events"]),
                "artifact_count": len(document["files"]),
            }
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)

    def documents(self, backend=None):
        if not self.path.exists():
            return [], []
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,document_hash,document FROM cases"
                + (" WHERE backend IN (?,?)" if backend else ""),
                (backend, "*") if backend else (),
            ).fetchall()
        documents, rejected = [], []
        for eid, expected, raw in rows:
            try:
                parsed = json.loads(raw)
                if digest(parsed) != expected or parsed.get("id") != eid:
                    raise EvidenceError("stored experience metadata checksum mismatch")
                documents.append(verify_bundle(self.blobs / eid, expected))
            except (OSError, ValueError, KeyError) as error:
                rejected.append({"id": eid, "reason": str(error)})
        return documents, rejected

    def get(self, eid):
        if not re.fullmatch(r"exp-[0-9a-f]{24}", eid):
            raise ValueError("invalid experience id")
        docs, rejected = self.documents()
        result = next((d for d in docs if d["id"] == eid), None)
        if result is None:
            raise EvidenceError(
                next((d["reason"] for d in rejected if d["id"] == eid), "experience not found")
            )
        return result


def terms(text):
    result = set()
    for token in re.findall(r"\w+", text.casefold(), flags=re.UNICODE):
        if any("\u4e00" <= c <= "\u9fff" for c in token):
            result.update(token[i : i + 2] for i in range(max(1, len(token) - 1)))
        elif token not in {"a", "the", "to", "of", "and", "in", "is", "task", "with", "for"}:
            result.add(token)
    return result


def rank_cases(documents, query, context, limit=5):
    if not isinstance(query, str) or not query.strip() or len(query) > 2000:
        raise ValueError("query must contain 1..2000 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10:
        raise ValueError("limit must be 1..10")
    context = strings_map(context, "context")
    wanted = terms(query)
    ranked = []
    for doc in documents:
        if any(context.get(key) != value for key, value in doc["conditions"].items()):
            continue
        available = terms(
            " ".join(
                [
                    doc["summary"],
                    doc["approach"],
                    doc["possible_cause"],
                    doc["source"]["instruction"],
                    *doc["conditions"].values(),
                ]
            )
        )
        overlap = wanted & available
        if overlap:
            ranked.append((len(overlap) / math.sqrt(max(1, len(available))), doc, sorted(overlap)))
    ranked.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [
        {"document": copy.deepcopy(doc), "matched_terms": matched}
        for _, doc, matched in ranked[:limit]
    ]
