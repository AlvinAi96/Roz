"""策略子进程只能通过单条 JSON 请求调用宿主。程序退出即撤销本段入口。"""

import json
from pathlib import Path
import subprocess
import sys


class ProgramError(ValueError):
    """只携带有界的错误类别，不返回宿主异常。"""


def run(source, invoke):
    if not isinstance(source, str) or not 1 <= len(source) <= 16000:
        raise ProgramError("需要 1 到 16000 字符的源码")
    # 独立解释器避免在持有仿真和模型连接的进程中解析不受信任的表达式。
    with subprocess.Popen(
        [sys.executable, "-I", "-S", str(Path(__file__).resolve())],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={"LANG": "C.UTF-8"},
        text=True,
        encoding="utf-8",
    ) as child:
        try:
            outgoing = source
            while True:
                try:
                    print(json.dumps(outgoing, allow_nan=False), file=child.stdin, flush=True)
                    raw = child.stdout.readline(1000000)
                    if not raw:
                        raise ProgramError("程序进程退出或超过资源限制")
                    message = json.loads(raw)
                except (BrokenPipeError, json.JSONDecodeError) as exc:
                    raise ProgramError("程序通信中断") from exc
                if "error" in message:
                    raise ProgramError(message["error"])
                if "result" in message:
                    return message["result"]
                # 宿主异常和强制停止不能作为可捕获的值交给程序。
                outgoing = invoke(message["call"])
        finally:
            if child.poll() is None:
                child.kill()


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from roz.runtime.worker import enforce_worker_limits
    from roz.runtime.restricted import Interpreter

    enforce_worker_limits()
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def call(operation):
        print(json.dumps({"call": operation}, allow_nan=False), flush=True)
        return json.loads(input())

    try:
        code = json.loads(input())
        result = Interpreter({"call": call}, max_operations=20000).run(code)
        print(json.dumps({"result": result}, allow_nan=False), flush=True)
    except Exception as error:
        print(json.dumps({"error": type(error).__name__}), flush=True)


if __name__ == "__main__":
    main()
