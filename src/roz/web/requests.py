"""只读公开请求和工具回执。按请求号与操作号关联，不从日志行号推断控制步。"""

import hashlib
import json
import math
import re

from roz.records.redaction import redact

_FRAME = re.compile(r"[0-9a-f]{64}\.png")
_COMMANDS = {"plan", "tool", "execute", "observe", "finish", "batch"}


class RequestLog:
    def __init__(self, root):
        self.root = root
        self.benchmark = None
        self.requests = []
        self.frames = set()
        log = root / "policy-events.jsonl"
        if not log.is_file() or log.is_symlink():
            raise ValueError("请指定含 run.json 或 policy-events.jsonl 的单个运行目录")
        with log.open(encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                try:
                    row = json.loads(line)
                    # Python 的 JSON 解码器默认允许 NaN 和无穷大，浏览器无法解析这些数值。
                    json.dumps(row, allow_nan=False)
                    self._append(row)
                except (KeyError, ValueError, TypeError, AttributeError) as exc:
                    raise ValueError(
                        f"policy-events.jsonl 第 {line_no} 行格式或调用编号异常"
                    ) from exc
        if not self.requests:
            raise ValueError("运行目录没有可回放的请求")

    def _append(self, row):
        if sum(k in row for k in ("command", "submitted", "receipt")) != 1:
            raise ValueError
        benchmark = row["benchmark"]
        request = row["request"]
        op = row["operation"]
        if self.benchmark is None:
            self.benchmark = benchmark
        if (
            not isinstance(benchmark, str)
            or benchmark != self.benchmark
            or type(request) is not int
            or request < 1
            or type(op) is not int
            or op < 0
        ):
            raise ValueError
        current = self.requests[-1] if self.requests else None
        if "command" in row:
            if current and request <= current["request"]:
                raise ValueError
            if row["command"] not in _COMMANDS or not isinstance(row["payload"], dict):
                raise ValueError
            self.requests.append(
                dict(
                    request=request,
                    command=row["command"],
                    payload=redact(row["payload"]),
                    operations=[],
                )
            )
            return
        if not current or current["request"] != request:
            raise ValueError
        operations = current["operations"]
        if "submitted" in row:
            if not op or (operations and op <= operations[-1]["operation"]):
                raise ValueError
            operations.append(dict(operation=op, submitted=redact(row["submitted"]), images=[]))
            return
        if not operations or op != operations[-1]["operation"] or "receipt" in operations[-1]:
            raise ValueError
        images = row.get("images", [])
        if not isinstance(images, list) or not all(_FRAME.fullmatch(name) for name in images):
            raise ValueError
        if type(row["ok"]) is not bool or not isinstance(row["receipt"], dict):
            raise ValueError
        self.frames.update(images)
        seconds = row.get("seconds")
        operations[-1].update(
            receipt=redact(row["receipt"]),
            ok=row["ok"],
            images=images,
            seconds=seconds
            if type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0
            else None,
        )

    def frame(self, filename):
        """只提供当前回执明确引用且内容与文件名相符的 PNG。"""
        if filename not in self.frames:
            return None
        folder = self.root / "policy-frames"
        path = folder / filename
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            return None
        try:
            image = path.read_bytes()
        except OSError:
            return None
        if (
            image.startswith(b"\x89PNG\r\n\x1a\n")
            and hashlib.sha256(image).hexdigest() == filename[:-4]
        ):
            return image
