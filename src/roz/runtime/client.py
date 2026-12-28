"""CLI、策略与受限工作进程共用的本机客户端。每次调用使用独立连接，不自动重试。"""

import json
import os
import socket
import uuid
from contextlib import contextmanager
from pathlib import Path

from roz.records.store import dumps

MAX_REQUEST = 1024**2
MAX_RESPONSE = 16 * 1024**2


@contextmanager
def socket_address(path):
    """Linux 的 Unix 地址最多 107 字节，深层目录用已打开的父目录定位。"""
    if len(os.fsencode(path)) <= 107:
        yield str(path)
        return
    target = Path(path)
    descriptor = os.open(target.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        yield f"/proc/self/fd/{descriptor}/{target.name}"
    finally:
        os.close(descriptor)


def cleanup_socket(root):
    """工作进程被强制终止时，由等待它退出的监督进程清理残留套接字。"""
    path = Path(root) / "private/session.sock"
    if path.is_socket() and not path.is_symlink():
        path.unlink(missing_ok=True)


class InvalidArguments(RuntimeError):
    """参数不符合工具契约，详细异常只写入私有诊断。"""


class SessionError(RuntimeError):
    """保留调用编号，使调用方可以在断线后追查原请求。"""

    def __init__(self, code, message, call_id, *, incident=None):
        self.incident = incident
        self.code, self.message, self.call_id = code, message, call_id
        super().__init__(f"{code} ({call_id}): {message}")

    def json(self):
        return {
            "call_id": self.call_id,
            "ok": False,
            "error": {"code": self.code, "message": self.message},
        }


class Client:
    def __init__(self, path=None, *, timeout=5410, segment_token=None):
        self.path = str(path or os.getenv("ROZ_SESSION") or "")
        self.timeout = timeout
        self.segment_token = segment_token

    def call(self, tool, *, call_id=None, **args):
        """返回工具结果，错误通过 SessionError 传递。需要追踪时显式传入 call_id。"""
        return self.request(tool, args, call_id)["result"]

    def request(self, tool, args, call_id=None):
        """发送一行 JSON。开始发送后连接中断，动作可能已经生效。"""
        if call_id is None:
            call_id = uuid.uuid4().hex
        request = {"call_id": call_id, "tool": tool, "args": args}
        if self.segment_token is not None:
            request["segment_token"] = self.segment_token
        try:
            line = dumps(request).encode() + b"\n"
            if len(line) > MAX_REQUEST:
                raise ValueError("请求超过 1 MiB")
        except (ValueError, TypeError) as error:
            raise SessionError("INVALID_ARGUMENT", str(error), call_id) from error
        sent = False
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
                conn.settimeout(self.timeout)
                if not self.path:
                    raise OSError("请先设置 ROZ_SESSION 或指定 --run")
                with socket_address(self.path) as address:
                    conn.connect(address)
                sent = True
                conn.sendall(line)
                with conn.makefile("rb") as stream:
                    response = stream.readline(MAX_RESPONSE + 1)
            if len(response) > MAX_RESPONSE or not response.endswith(b"\n"):
                raise ValueError("响应不完整")
            data = json.loads(response)
            if (
                not isinstance(data, dict)
                or data.get("call_id") != call_id
                or type(data.get("ok")) is not bool
            ):
                raise ValueError("响应编号或格式不匹配")
            if data["ok"]:
                if "result" not in data:
                    raise ValueError("响应缺少结果")
                return data
            failure = data.get("error")
            if not isinstance(failure, dict) or not all(
                isinstance(failure.get(k), str) for k in ("code", "message")
            ):
                raise ValueError("错误格式不匹配")
            raise SessionError(
                failure["code"], failure["message"], call_id, incident=failure.get("incident")
            )
        except (OSError, ValueError) as error:
            if sent:
                raise SessionError(
                    "RESULT_UNKNOWN",
                    "未收到有效回执。请先查询当前状态，避免重复执行动作。",
                    call_id,
                ) from error
            raise SessionError(
                "SESSION_UNAVAILABLE", f"无法连接任务会话。{error}", call_id
            ) from error


def for_run(root=None):
    """指定运行目录时只连接该目录，不回退到另一个环境变量中的会话。"""
    if root is None:
        return Client()
    try:
        path = json.loads((Path(root) / "host.json").read_text())["session"]
        if not isinstance(path, str) or not path:
            raise ValueError("缺少地址")
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise SessionError("SESSION_UNAVAILABLE", "运行目录缺少有效的宿主地址", None) from error
    return Client(path)


def command(root, payload):
    """将本地宿主命令映射到套接字请求。"""
    operation = payload["command"]
    args = {key: value for key, value in payload.items() if key != "command"}
    if operation == "tool":
        return for_run(root).request(args["name"], args.get("arguments", {}))["result"]
    if operation == "check":
        operation = "check_task"
    return for_run(root).request(operation, args)["result"]
