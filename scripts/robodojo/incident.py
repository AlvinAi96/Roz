"""只读复核单次中断。区分终止证据和可恢复的断流事件。"""

import json
from pathlib import Path


def diagnose(folder):
    d = Path(folder)

    def read(name):
        path = d / name
        return path.read_text(errors="replace") if path.is_file() else ""

    def record(name):
        try:
            value = json.loads(read(name) or "{}")
            return value if isinstance(value, dict) else {}
        except ValueError:
            return {}

    rc = record("host.json").get("rc")
    receipt = record("receipt.json")
    log = read("policy.log")
    error = str(receipt.get("error") or "")
    # 优先读结构化终止证据，保留旧回执的文本兼容路径。
    incident = receipt.get("incident")
    code = incident.get("code") if isinstance(incident, dict) else None
    if rc in (-11, 139) or "Fatal Python error: Segmentation fault" in read("host.log"):
        kind = "host_segfault"
    elif rc in (124, 137):
        kind = "host_timeout_or_killed"
    elif rc not in (None, 0):
        kind = "host_error"
    elif (d / "action.timeout").exists() or "_queue.Empty" in log and "in get_action" in log:
        kind = "action_timeout"
    elif (d / "frame.timeout").exists():
        kind = "frame_timeout"
    elif code == "STREAM_LOST":
        kind = "stream_lost"
    elif code == "DEADLINE_REACHED" or "model-policy deadline" in error:
        kind = "model_timeout"
    elif receipt.get("provider_error") or "provider turn failed" in error or "retry False" in log:
        kind = "model_error"
    else:
        kind = "unclassified"
    return dict(
        kind=kind,
        host_rc=rc,
        model_status=receipt.get("status"),
        disconnects=log.count("responseStreamDisconnected"),
    )


if __name__ == "__main__":
    import sys

    for folder in sys.argv[1:]:
        print(json.dumps(dict(task=Path(folder).name, **diagnose(folder))))
