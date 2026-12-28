"""本机只读页面与当前任务的套接字共用生命周期。"""

import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from roz.records.redaction import redact
from roz.records.store import dumps, read_events
from roz.records.terminal import terminal_summary
from roz.runtime.access import public_artifact
from roz.runtime.segments.catalog import tool_catalog
from roz.runtime.ipc import SessionServer
from roz.web.pages import FILES, page


def make_server(runtime, port=0, *, standalone=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send(self, status, value, content_type="application/json"):
            content = (
                bytes(value)
                if isinstance(value, (bytes, bytearray))
                else dumps(value).encode()
                if content_type == "application/json"
                else value
            )
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                # 客户端超时不撤销已执行的操作，也不重复写入响应。
                return

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/state":
                # 这里直接读取内存，事件列表则已经在写入记录时处理过。
                state = {
                    **runtime.meta,
                    "branch": runtime.branch,
                    "budget": runtime.budget(),
                    "plan": runtime.plan,
                    "memory": runtime.memory,
                    "task": runtime.task.json(),
                    "healthy": runtime.healthy,
                    "active": runtime.active,
                    "scene_revision": runtime.scene_revision,
                }
                self.send(200, redact(state))
            elif path == "/api/terminal":
                self.send(200, terminal_summary(runtime.records.root, runtime.finished))
            elif path == "/api/events":
                events = runtime.records.root / "events.jsonl"
                with runtime.records.lock:
                    values = read_events(events)[0]
                self.send(200, values)
            elif path == "/api/tools":
                self.send(
                    200,
                    {
                        "tools": tool_catalog(runtime.access.json(), runtime.interface),
                        "unavailable_categories": []
                        if runtime.learning.models
                        else ["learned_policy"],
                        "learned_policies": runtime.meta["learned_policies"],
                    },
                )
            elif path == "/api/costs":
                self.send(
                    200,
                    {
                        "budget": runtime.budget(),
                        "model": runtime.accounting.summary(),
                        "learned_policy": runtime.learning.summary(),
                    },
                )
            elif path in FILES:
                body, content_type = page(path)
                self.send(200, body, content_type)
            elif path.startswith("/artifacts/"):
                relative = unquote(path.removeprefix("/artifacts/"))
                target = (runtime.records.root / relative).resolve()
                # Only public evidence artifacts; never expose host credentials.
                allowed = (
                    runtime.records.root in target.parents
                    and public_artifact(relative, runtime.access.json())
                    and public_artifact(
                        target.relative_to(runtime.records.root).as_posix(), runtime.access.json()
                    )
                )
                if (
                    runtime.records.root not in target.parents
                    or not allowed
                    or not target.is_file()
                ):
                    self.send(404, {"error": "artifact not found"})
                else:
                    content_type = mimetypes.guess_type(target.name)[0] or "text/plain"
                    if content_type == "text/html":
                        content_type = "text/plain"
                    self.send(200, target.read_bytes(), content_type)
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            # 浏览器入口仅供查看。所有写操作统一由会话套接字处理。
            self.send(403, {"error": "只读页面，请通过 ROZ_SESSION 调用工具"})

    class Viewer(ThreadingHTTPServer):
        def server_close(self):
            if getattr(self, "session", None) is not None:
                self.session.close()
                self.session = None
            super().server_close()

    server = Viewer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        server.session = SessionServer(runtime, stop_host=server.shutdown, standalone=standalone)
        runtime.session_path = server.session.path
        runtime.records.artifact(
            "host.json", {"url": server.base_url, "session": runtime.session_path}
        )
    except BaseException:
        server.server_close()
        raise
    (runtime.records.root / "host.json").chmod(0o600)
    return server


def start_thread(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread
