"""会话专用的 Unix 套接字。管理命令和脚本内工具调用使用不同的授权范围。"""

import json
import re
import secrets
import socketserver
import threading
from pathlib import Path

from roz.records.store import dumps
from roz.runtime.budget import BudgetExceeded
from roz.runtime.client import InvalidArguments, MAX_REQUEST, cleanup_socket, socket_address
from roz.runtime.segments.runner import execute


def failure(call_id, code, message):
    return {"call_id": call_id, "ok": False, "error": {"code": code, "message": message}}


class RequestHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(30)
        try:
            line = self.rfile.readline(MAX_REQUEST + 1)
            if not line.endswith(b"\n") or len(line) > MAX_REQUEST:
                raise ValueError
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError
        except (OSError, ValueError, RecursionError):
            response = failure(None, "INVALID_ARGUMENT", "需要一行完整的 JSON 请求")
            request = {}
        else:
            response = self.server.invoke(request)
        try:
            self.wfile.write(dumps(response).encode() + b"\n")
        except OSError:
            # 断线可能发生在执行后，调用编号和执行事件均保留。
            pass
        finally:
            if (
                response["ok"]
                and request["tool"] == "finish"
                and request["args"].get("close_host") is True
                and self.server.standalone
            ):
                self.server.stop_host()


class SessionServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, runtime, *, stop_host, standalone):
        self.runtime = runtime
        self.stop_host = stop_host
        self.standalone = standalone
        self.seen = set()
        self.lock = threading.Lock()
        private = runtime.records.root / "private"
        private.chmod(0o700)
        self.path = str(private / "session.sock")
        with socket_address(self.path) as address:
            super().__init__(address, RequestHandler)
        Path(self.path).chmod(0o600)
        self.thread = threading.Thread(target=self.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()

    def close(self):
        self.shutdown()
        self.server_close()
        self.thread.join()
        cleanup_socket(self.runtime.records.root)

    def invoke(self, request):
        call_id = request.get("call_id")
        name = request.get("tool")
        args = request.get("args")
        if not isinstance(call_id, str) or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,128}", call_id):
            return failure(None, "INVALID_ARGUMENT", "调用编号缺失或格式无效")
        if (
            not isinstance(name, str)
            or not isinstance(args, dict)
            or set(request) - {"call_id", "tool", "args", "segment_token"}
        ):
            return failure(call_id, "INVALID_ARGUMENT", "工具名或参数不合法")
        with self.lock:
            if call_id in self.seen:
                return failure(call_id, "DUPLICATE_CALL", "该编号已使用，请核对原请求的记录")
            self.seen.add(call_id)
        session = self.runtime
        session.call.call_id = call_id
        incident = None
        session.event("call_started", tool=name)
        try:
            if "segment_token" in request:
                # 在锁内复核。脚本超时后，队列中的旧请求不能再改变场景。
                with session.tool_lock:
                    token = request["segment_token"]
                    if (
                        not session.segment_token
                        or not isinstance(token, str)
                        or not secrets.compare_digest(session.segment_token, token)
                    ):
                        raise ValueError("脚本已结束")
                    value = session.tool(name, args)
            elif name == "stop":
                value = session.request_cancel(**args)
            elif not session.command_lock.acquire(blocking=False):
                session.event("call_failed", tool=name, code="SESSION_BUSY")
                return failure(call_id, "SESSION_BUSY", "另一个命令仍在执行")
            else:
                try:
                    value = self.dispatch(name, args)
                finally:
                    session.command_lock.release()
            session.event("call_finished", tool=name)
            return {"call_id": call_id, "ok": True, "result": value}
        except (KeyError, TypeError, ValueError, InvalidArguments) as error:
            code = "INVALID_ARGUMENT"
            message = (
                str(error) if session.access.privileged else "请检查工具名、参数、分支与运行模式"
            )
        except BudgetExceeded as error:
            incident = error.event
            code, message = "BUDGET_EXCEEDED", str(error)
        except Exception as error:
            code = "TOOL_FAILED"
            message = str(error) if session.access.privileged else "运行失败，请先检查当前状态"
        finally:
            del session.call.call_id
        extra = {"incident": incident.host()} if incident else {}
        session.event("call_failed", tool=name, call_id=call_id, code=code, **extra)
        response = failure(call_id, code, message)
        if incident:
            response["error"]["incident"] = incident.public() or {"code": incident.rule.code}
        return response

    def dispatch(self, name, args):
        """外层命令持有命令锁，等待组合脚本期间仍可处理带脚本令牌的工具。"""
        session = self.runtime
        if name == "context":
            return session.context(**args)
        if name == "model-call":
            with session.tool_lock:
                if session.shutdown_requested.is_set():
                    raise ValueError("宿主正在关闭")
                return session.accounting.record(**args["call"])
        if name == "finish":
            if set(args) - {"close_host"} or type(args.get("close_host", False)) is not bool:
                raise ValueError("结束参数无效")
            return session.seal_grade()
        if name == "restore":
            return session.restore(args["checkpoint"], args["reflection"])
        session.guard()
        if name == "operation":
            return session.adapter.control.invoke(session, **args)
        if name == "plan":
            return session.set_plan(**args)
        if name == "submit":
            segment = args["segment"]
            goal = segment["goal"]
            existing = next((step for step in session.plan if step["id"] == segment["id"]), None)
            if existing is None:
                session.set_plan([*session.plan, {"id": segment["id"], "goal": goal}])
            elif existing["goal"] != goal:
                raise ValueError("阶段目标变更，请先更新计划")
            return execute(session, segment)
        if name == "execute":
            return execute(session, args["segment"])
        if name in {
            "grasp_visible",
            "place_visible",
            "transfer_visible",
            "translate_visible",
            "adjust_view",
        }:
            raise ValueError("闭环动作需要已通过前置检查的程序令牌")
        if name == "check_task":
            return session.check({"kind": "task_success"}, level="task")
        if name == "checkpoint":
            return session.checkpoint(**args)
        return session.tool(name, args)
