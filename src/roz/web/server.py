"""从磁盘读取已保存的运行目录，提供本机只读回放。"""

import gzip
import json
import mimetypes
import os
import re
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from roz.records.store import dumps, read_events
from roz.runtime.access import public_artifact
from roz.web.activity import recorded_activity
from roz.web.pages import FILES, page
from roz.web.requests import RequestLog


class ReplayServer(ThreadingHTTPServer):
    # 页面资源和录像分段会同时建立连接，避免 SSH 转发下并发加载时重试。
    request_queue_size = 32


def finished(root):
    events = read_events(root / "events.jsonl")[0]
    completed = any(e.get("kind") == "run_finished" for e in events)
    if (root / "supervisor.json").exists():
        supervision = json.loads((root / "supervisor.json").read_text())
        completed = supervision.get("status") not in ("starting", "running") and (
            completed or supervision.get("termination_confirmed") is True
        )
    return completed


def viewer(root, *, plan=None, demos=None, catalog=None):
    """建立回放索引与只读路由。启动服务前完成文件核验。"""
    if demos is not None and plan is None:
        raise ValueError("--demos 需与 --plan 一起使用")
    native = None
    batch = None
    if catalog is not None:
        from roz.web.catalog import Catalog

        batch = Catalog(catalog)
        single = None
    elif plan is not None:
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
            single_activity = recorded_activity(root, native)

    @lru_cache(maxsize=8)
    def requests_for(directory, is_native):
        if native is not None:
            return native
        if not is_native and not finished(directory):
            raise ValueError("运行尚未结束")
        return RequestLog(directory)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            try:
                self.read_page()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                self.close_connection = True

        def read_page(self):
            path = unquote(urlsplit(self.path).path)
            if path == "/favicon.ico":
                return self.send_body(204, b"", "image/x-icon")
            selected = single
            is_native = native is not None
            key = None
            if batch is not None:
                if path == "/":
                    return self.send_body(200, batch.page(), "text/html; charset=utf-8")
                if path.startswith("/posters/") and path.endswith(".jpg"):
                    file = batch.posters.get(path[9:-4])
                    if file is None or file.is_symlink():
                        return self.send_body(404, b"not found", "text/plain")
                    return self.send_body(200, file.read_bytes(), "image/jpeg")
                if path.startswith("/videos/"):
                    return self.send_video(
                        batch.videos.get(path.removeprefix("/videos/").removesuffix(".mp4")), path
                    )
                if path.startswith(("/cases/", "/runs/")):
                    key, slash, subpath = path.split("/", 2)[2].partition("/")
                    is_native = key in batch.native
                    if slash:
                        selected = batch.runs.get(key)
                        path = "/" + subpath
                        if selected is not None and path == "/api/replay":
                            info = dict(batch.replays[key])
                            info["activity"] = batch.activity.get(key, {})
                            info["siblings"] = [
                                card["key"]
                                for card in batch.cards
                                if card["available"] and card["suite"] == info["suite"]
                            ]
                            return self.send_body(200, dumps(info).encode(), "application/json")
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
                    log = requests_for(root, is_native)
                except (ValueError, OSError):
                    return self.send_body(404, b"no completed recording", "text/plain")
                if path == "/api/requests":
                    return self.send_body(200, dumps(log.requests).encode(), content_type)
                frame = log.frame(path.removeprefix("/policy-frames/"))
                if frame is None:
                    return self.send_body(404, b"frame unavailable", "text/plain")
                return self.send_body(200, frame, "image/png")
            if is_native:
                # 原生目录只提供已选字段与回执引用的图片，不开放通用文件路由。
                if path == "/api/state":
                    value = {"outcome": meta}
                    if batch is None:
                        value["activity"] = single_activity
                    return self.send_body(200, dumps(value).encode(), content_type)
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
                if (
                    state["has_policy_log"]
                    and (batch is None or not batch.activity.get(key))
                    and not (root / "private").is_symlink()
                    and (root / "private/codex-policy-result.json").is_file()
                ):
                    try:
                        state["activity"] = recorded_activity(root, requests_for(root, False))
                    except (ValueError, OSError):
                        pass  # 运行中或记录不完整时继续展示原有状态。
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

        def send_meta(self, status, size, content_type, headers):
            self.send_response(status)
            media = content_type.startswith(("video/", "image/")) or (
                content_type == "font/woff2" and self.path in FILES
            )
            self.send_header("Cache-Control", "private, max-age=3600" if media else "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if content_type.startswith("text/html"):
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                    "base-uri 'none'; frame-ancestors 'self'",
                )
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()

        def send_body(self, status, body, content_type, headers=()):
            if (
                content_type.startswith(("application/json", "text/"))
                and len(body) > 8192
                and "gzip" in self.headers.get("Accept-Encoding", "").replace(" ", "").split(",")
            ):
                body = gzip.compress(body, compresslevel=2)
                headers = (*headers, ("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding"))
            self.send_meta(status, len(body), content_type, headers)
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_video(self, video, path):
            """拖动录像时只发送浏览器请求的区间，避免整段载入内存。"""
            if (
                video is None
                or video.is_symlink()
                or not video.is_file()
                or not path.endswith(".mp4")
            ):
                return self.send_body(404, b"not found", "text/plain")
            with video.open("rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                status, start, stop = 200, 0, size - 1
                headers = [("Accept-Ranges", "bytes")]
                header = self.headers.get("Range")
                if header is not None:
                    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header)
                    if match and match[1]:
                        start = int(match[1])
                        if match[2]:
                            stop = min(stop, int(match[2]))
                    elif match and match[2]:
                        start = max(size - int(match[2]), 0)
                    else:
                        start = size
                    if start > stop:
                        headers.append(("Content-Range", f"bytes */{size}"))
                        return self.send_body(416, b"invalid range", "text/plain", headers)
                    status = 206
                    headers.append(("Content-Range", f"bytes {start}-{stop}/{size}"))
                length = stop - start + 1
                self.send_meta(status, length, "video/mp4", headers)
                if self.command != "HEAD" and length:
                    self.connection.sendfile(stream, start, length)

    if catalog is not None:
        source = {"catalog": str(Path(catalog).resolve())}
    elif plan is not None:
        source = {"plan": str(Path(plan).resolve())}
    else:
        source = {"run": str(root)}
    return Handler, source


def serve(root, port, *, plan=None, demos=None, catalog=None):
    handler, source = viewer(root, plan=plan, demos=demos, catalog=catalog)
    server = ReplayServer(("127.0.0.1", port), handler)
    print(dumps({"viewer": f"http://127.0.0.1:{server.server_port}", **source}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
