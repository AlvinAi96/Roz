"""在 Linux 下清理本次试验拥有的进程树。核对 PID 启动时间后才发信号，防止误伤复用号码的进程。"""

import os
import signal
import subprocess
import time
from pathlib import Path


def adopt_descendants():
    """Dedicated trial workers adopt orphaned policy children on Linux."""
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "cannot enable trial child adoption")


def process_info(pid):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        fields = raw[raw.rfind(")") + 2 :].split()
        return {
            "pid": int(pid),
            "parent": int(fields[1]),
            "start": int(fields[19]),
            "state": fields[0],
        }
    except (OSError, ValueError, IndexError):
        return None


def process_table():
    result = {}
    for path in Path("/proc").iterdir():
        if path.name.isdigit():
            value = process_info(int(path.name))
            if value:
                result[value["pid"]] = value
    return result


def observe_owned(root, known=None):
    table = process_table()
    known = dict(known or {})
    if root not in known and root in table:
        known[root] = table[root]["start"]
    owners = {pid for pid, start in known.items() if pid in table and table[pid]["start"] == start}
    while True:
        children = {pid for pid, row in table.items() if row["parent"] in owners}
        new = children - owners
        if not new:
            break
        owners.update(new)
    known.update({pid: table[pid]["start"] for pid in owners})
    return known


def signal_owned(pid, start, sig):
    current = process_info(pid)
    if current and current["start"] == start and current["state"] != "Z":
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            pass


def terminate_tree(root, known=None):
    known = observe_owned(root, known)
    # Stop parents before taking the final descendant snapshot so trusted
    # subprocesses cannot keep spawning while cleanup walks the tree.
    for _ in range(32):
        for pid, start in known.items():
            signal_owned(pid, start, signal.SIGSTOP)
        expanded = observe_owned(root, known)
        if expanded == known:
            break
        known = expanded
    for pid, start in reversed(list(known.items())):
        signal_owned(pid, start, signal.SIGKILL)
    deadline = time.monotonic() + 1.0
    while True:
        alive = []
        for pid, start in known.items():
            row = process_info(pid)
            if row and row["start"] == start and row["state"] != "Z":
                alive.append(pid)
        if not alive:
            return
        if time.monotonic() >= deadline:
            raise OSError("could not confirm termination of owned processes: " + str(alive))
        time.sleep(0.005)


def wait_owned(process, seconds, adopted_parent=None, *, cancelled=None):
    deadline = time.monotonic() + max(0.0, seconds)

    def snapshot(known=None):
        value = observe_owned(adopted_parent or process.pid, known)
        value.pop(adopted_parent, None)
        return value

    known = snapshot()
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or (cancelled is not None and cancelled()):
                terminate_tree(process.pid, snapshot(known))
                process.wait()
                return process.returncode, remaining <= 0
            try:
                code = process.wait(timeout=min(0.2, remaining))
                terminate_tree(process.pid, snapshot(known))
                return code, False
            except subprocess.TimeoutExpired:
                known = snapshot(known)
    except BaseException:
        terminate_tree(process.pid, known)
        process.wait()
        raise
