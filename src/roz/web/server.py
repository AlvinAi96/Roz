"""从磁盘读取已保存的运行目录，提供本机只读回放。"""

import json
import mimetypes
import re
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from roz.records.store import dumps, read_events
from roz.runtime.access import public_artifact
from roz.web.pages import FILES, page
from roz.web.requests import RequestLog


def finished(root):
    events = read_events(root / "events.jsonl")[0]
    completed = any(e.get("kind") == "run_finished" for e in events)
    if (root / "supervisor.json").exists():
        supervision = json.loads((root / "supervisor.json").read_text())
        completed = supervision.get("status") not in ("starting", "running") and (
            completed or supervision.get("termination_confirmed") is True
        )
    return completed


def serve(root, port, *, plan=None, demos=None):
    if demos is not None and plan is None:
        raise ValueError("--demos 需与 --plan 一起使用")
    native = None
    batch = None
    if plan is not None:
        from roz.web.batch import BatchView

        batch = BatchView(plan, demos)
        single = None
    else:
        root = Path(root).resolve()
        if (root / "run.json").is_file():
            single = (root, json.loads((root / "run.json").read_text()))
        else:
            from roz.web.outcomes import outcome

            native = RequestLog(root)
            single = (root, outcome(root, native.benchmark))

    @lru_cache(maxsize=8)
    def requests_for(directory):
        if native is not None:
            return native
        if not finished(directory):
            raise ValueError("运行尚未结束")
        return RequestLog(directory)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            path = unquote(urlsplit(self.path).path)
            if path == "/favicon.ico":
                return self.send_body(204, b"", "image/x-icon")
            selected = single
            if batch is not None:
                if path == "/":
                    return self.send_body(200, batch.page(), "text/html; charset=utf-8")
                if path.startswith("/videos/"):
                    return self.send_video(
                        batch.videos.get(path.removeprefix("/videos/").removesuffix(".mp4")), path
                    )
                if path.startswith("/cases/"):
                    key, slash, subpath = path.removeprefix("/cases/").partition("/")
                    if slash:
                        selected = batch.runs.get(key)
                        path = "/" + subpath
                        if selected is not None and path == "/api/replay":
                            return self.send_body(
                                200, dumps(batch.replays[key]).encode(), "application/json"
                            )
                        if selected is not None and path == "/debug":
                            self.send_response(302)
                            self.send_header("Location", f"/cases/{key}/")
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
            if path in FILES and path.startswith("/assets/"):
                body, content_type = page(path)
                return self.send_body(200, body, content_type)
            if selected is None:
                return self.send_body(404, b"not found", "text/plain")
            root, meta = selected
            content_type = "application/json"
            status = 200
            if path in FILES:
                return self.send_body(200, *page(path))
            if path == "/api/requests" or path.startswith("/policy-frames/"):
                try:
                    log = requests_for(root)
                except (ValueError, OSError):
                    return self.send_body(404, b"no completed recording", "text/plain")
                if path == "/api/requests":
                    return self.send_body(200, dumps(log.requests).encode(), content_type)
                frame = log.frame(path.removeprefix("/policy-frames/"))
                if frame is None:
                    return self.send_body(404, b"frame unavailable", "text/plain")
                return self.send_body(200, frame, "image/png")
            if native is not None:
                # 原生目录只提供已选字段与回执引用的图片，不开放通用文件路由。
                if path == "/api/state":
                    return self.send_body(200, dumps({"outcome": meta}).encode(), content_type)
                if path == "/api/terminal":
                    value = {"available": True, "status": meta["status"]}
                    return self.send_body(200, dumps(value).encode(), content_type)
                return self.send_body(404, b"not found", "text/plain")
            if path == "/api/state":
                state = json.loads((root / "state.json").read_text())
                if (root / "progress.json").exists():
                    state.update(json.loads((root / "progress.json").read_text()))
                if (root / "supervisor.json").exists():
                    supervision = json.loads((root / "supervisor.json").read_text())
                    state["host_supervision"] = (
                        supervision
                        if meta.get("information_access", {}).get("privileged", True)
                        else {
                            key: supervision.get(key)
                            for key in (
                                "status",
                                "wall_s",
                                "termination_confirmed",
                                "worker_exit_code",
                            )
                        }
                    )
                    state["active"] = (
                        None
                        if supervision["status"] not in ("starting", "running")
                        else state.get("active")
                    )
                    if supervision["status"] == "timeout":
                        state["budget"]["seconds_remaining"] = 0.0
                state["has_policy_log"] = (root / "policy-events.jsonl").is_file()
                body = dumps({**meta, **state}).encode()
            elif path == "/api/terminal":
                from roz.records.terminal import terminal_summary

                body = dumps(terminal_summary(root, finished(root))).encode()
            elif path == "/api/events":
                body = dumps(read_events(root / "events.jsonl")[0]).encode()
            elif path == "/api/execution":
                from roz.records.execution import execution_trace

                body = dumps(execution_trace(read_events(root / "events.jsonl")[0])).encode()
            elif path == "/api/costs":
                from roz.records.accounting import load_run_report

                report = load_run_report(root)
                body = dumps(
                    {
                        "budget": {
                            "actions_used": report["actions_debited"],
                            "actions_confirmed": report["actions_confirmed"],
                            "actions_unconfirmed": report["unconfirmed_actions"],
                        },
                        "model": report["model"],
                        "learned_policy": report["learned_policy"],
                        "vla": report["vla"],
                    }
                ).encode()
            elif path.startswith("/artifacts/"):
                relative = path.removeprefix("/artifacts/")
                target = (root / relative).resolve()
                allowed = (
                    root in target.parents
                    and public_artifact(relative, meta.get("information_access", {}))
                    and public_artifact(
                        target.relative_to(root).as_posix(), meta.get("information_access", {})
                    )
                )
                if root not in target.parents or not allowed or not target.is_file():
                    status, body = 404, b"not found"
                else:
                    body = target.read_bytes()
                    content_type = mimetypes.guess_type(target.name)[0] or "text/plain"
                    if content_type == "text/html":
                        content_type = "text/plain"
            else:
                status, body = 404, b"not found"
            self.send_body(status, body, content_type)

        def send_body(self, status, body, content_type, headers=()):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def send_video(self, video, path):
            """MP4 支持浏览器按字节请求，便于拖动播放进度。"""
            if video is None or not path.endswith(".mp4"):
                return self.send_body(404, b"not found", "text/plain")
            body = video.read_bytes()
            header = self.headers.get("Range")
            if header is None:
                return self.send_body(200, body, "video/mp4", (("Accept-Ranges", "bytes"),))
            match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header)
            if match and (match[1] or match[2]):
                end = len(body) - 1
                if match[1]:
                    start = int(match[1])
                    stop = min(int(match[2]), end) if match[2] else end
                else:
                    start, stop = max(len(body) - int(match[2]), 0), end
                if start <= stop:
                    return self.send_body(
                        206,
                        body[start : stop + 1],
                        "video/mp4",
                        (
                            ("Content-Range", f"bytes {start}-{stop}/{len(body)}"),
                            ("Accept-Ranges", "bytes"),
                        ),
                    )
            return self.send_body(
                416, b"invalid range", "text/plain", (("Content-Range", f"bytes */{len(body)}"),)
            )

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    source = {"plan": str(Path(plan).resolve())} if batch is not None else {"run": str(root)}
    print(dumps({"viewer": f"http://127.0.0.1:{server.server_port}", **source}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
