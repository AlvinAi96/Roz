"""只在已获准、即将下发的动作前存档。宿主故障单独记账，不影响策略回执。"""

from contextlib import contextmanager
import json
from pathlib import Path
import time

from roz.checks.common.budget import deadline
from .archive import Archive, digest, encoded, write


def _save(archive, ticket, capture):
    started = time.monotonic()
    try:
        step, limit, state = capture()
        data = dict(ticket, step=int(step), steps_limit=int(limit), state=archive.pack(state))
        data["method"] = state.get("method", "checkpoint")
        data["capture_s"] = time.monotonic() - started
        raw = encoded(data)
    except Exception as exc:
        # 不把物体名称、路径或模拟器堆栈交给模型。
        raw = encoded(dict(ticket, unavailable=type(exc).__name__))
    write(archive.root / f"{ticket['operation']:03d}.json", raw)


def receive(root, capture):
    """独立仿真进程消费一次性票据。自检和普通非评测会话没有票据。"""
    archive = Archive(root)
    path = archive.root / "pending.json"
    if path.is_file():
        ticket = json.loads(path.read_bytes())
        path.unlink()
        _save(archive, ticket, capture)


@contextmanager
def recording(root, interface, case, seconds, capture=None):
    """同进程直接存档。跨进程只传操作编号和预算，物理数据始终由仿真宿主写。"""
    root = Path(root)
    archive = Archive(root)
    archive.root.mkdir(mode=0o700, parents=True, exist_ok=False)
    actions = {
        n for group, names in interface.profile.groups if group.startswith("action/") for n in names
    }
    pending = []
    started = time.monotonic()
    log = root / "policy-events.jsonl"

    def before(op, request, operation, position, mode):
        if not isinstance(op, dict):
            return
        names = {op["op"]} if "op" in op else op.keys()
        if not actions.intersection(names):
            return
        end = deadline.get() or (started + seconds)
        ticket = dict(
            request=request,
            operation=operation,
            position=position,
            mode=mode,
            command=op,
            seconds_left=max(0.0, min(seconds, end - time.monotonic())),
            prefix=log.stat().st_size,
        )
        pending.append(operation)
        if capture is None:
            # 另一端不一定会收到被本体参数校验拒绝的请求。
            write(archive.root / "pending.json", encoded(ticket))
        else:
            _save(archive, ticket, capture)

    try:
        yield before
    finally:
        archive.root.joinpath("pending.json").unlink(missing_ok=True)
        files = {}
        for n in pending:
            path = archive.root / f"{n:03d}.json"
            if path.is_file():
                files[str(n)] = digest(path.read_bytes())
        index = dict(
            schema=1,
            suite=interface.profile.benchmark,
            case=case,
            calls=interface.limit,
            seconds=seconds,
            files=files,
            events=digest(log.read_bytes()) if log.exists() else None,
            skipped=[n for n in pending if str(n) not in files],
        )
        write(
            archive.root / "index.json", encoded(dict(index=index, sha256=digest(encoded(index))))
        )
