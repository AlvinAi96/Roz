"""监督单个仿真进程的整个生命周期，包括初始化、模型等待和退出。"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from roz.contracts import Limits
from roz.records.store import atomic_json
from roz.runtime.client import cleanup_socket
from roz.runtime.processes import adopt_descendants, wait_owned


def supervise(args):
    # Reserve the run before native initialization. Failed launches cannot be
    # silently retried into the same evidence directory.
    Limits(
        args.actions,
        args.programs,
        args.seconds,
        args.reserve,
        getattr(args, "cost_warning_usd", None),
    )
    root = Path(args.run).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if (root / "run.json").exists():
        raise ValueError("run already exists; select a new --run directory")
    reservation = root / "host-launch.json"
    started = time.monotonic()
    payload = vars(args).copy()
    payload.update(run=str(root), _started=started)
    with reservation.open("x") as stream:
        json.dump(payload, stream)
    adopt_descendants()
    status = "startup_error"
    error = None
    process = None
    receipt = {
        "run_id": root.name,
        "backend": args.backend,
        "seed": args.seed,
        "phase": args.phase,
        "limits": {
            "actions": args.actions,
            "programs": args.programs,
            "seconds": args.seconds,
            "reserve": args.reserve,
        },
        "status": "starting",
        "pid": os.getpid(),
        "scope": "Linux owned process tree; not a security sandbox",
    }
    atomic_json(root / "supervisor.json", receipt)
    old_handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    interrupted = False

    def stop(_sig, _frame):
        # Never unwind Popen.wait or its internal lock from a signal handler.
        # The supervisor handles the request between bounded waits.
        nonlocal interrupted
        interrupted = True

    for sig in old_handlers:
        signal.signal(sig, stop)
    try:
        env = dict(os.environ)
        env.update(getattr(args, "render_env", {}))
        vendor = env.get("__EGL_VENDOR_LIBRARY_FILENAMES")
        if (
            getattr(args, "render_env", {}).get("__EGL_VENDOR_LIBRARY_FILENAMES")
            and not Path(vendor).is_file()
        ):
            raise ValueError("找不到配置的 EGL 驱动描述文件")
        source = str(Path(__file__).resolve().parents[2])
        env["PYTHONPATH"] = source + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
        )
        process = subprocess.Popen(
            [sys.executable, "-m", "roz.runtime.host"],
            stdin=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
        process.stdin.write(json.dumps(payload).encode())
        process.stdin.close()
        atomic_json(
            root / "supervisor.json", {**receipt, "status": "running", "worker_pid": process.pid}
        )
        code, timeout = wait_owned(
            process,
            max(0.0, args.seconds - (time.monotonic() - started)),
            adopted_parent=os.getpid(),
            cancelled=lambda: interrupted,
        )
        status = (
            "timeout"
            if timeout
            else "operator_stopped"
            if interrupted
            else "worker_error"
            if code
            else "completed"
        )
        error = (
            None
            if interrupted or timeout or code == 0
            else "host worker exited with code " + str(code)
        )
    except KeyboardInterrupt:
        status = "operator_stopped"
    except BaseException as failure:
        error = str(failure)
        raise
    finally:
        try:
            # wait_owned handles interruptions after launch. Also cover a failure
            # while handing the configuration to the worker.
            if process is not None and process.poll() is None:
                from roz.runtime.processes import terminate_tree

                terminate_tree(process.pid)
                process.wait()
            cleanup_socket(root)
            atomic_json(
                root / "supervisor.json",
                {
                    **receipt,
                    "status": status,
                    "error": error,
                    "wall_s": time.monotonic() - started,
                    "worker_pid": process.pid if process else None,
                    "worker_exit_code": process.returncode if process else None,
                    "termination_confirmed": process is None or process.poll() is not None,
                    "task_scope": "latest recorded check only; termination is not physical task verification",
                },
            )
        finally:
            for sig, handler in old_handlers.items():
                signal.signal(sig, handler)
    return 0 if status in ("completed", "operator_stopped") else 1


def main():
    args = argparse.Namespace(**json.load(sys.stdin))
    from roz.records.store import dumps
    from roz.runtime.factory import create
    from roz.runtime.transport import make_server

    runtime = create(args)
    server = None
    status = "operator_stopped"
    online = getattr(args, "agent", "manual") == "codex"
    try:
        server = make_server(runtime, args.port, standalone=not online)
        os.environ["ROZ_SESSION"] = runtime.session_path
        print(
            dumps(
                {
                    "session": runtime.session_path,
                    "url": server.base_url,
                    "run": str(runtime.records.root),
                    "supervised": True,
                }
            ),
            flush=True,
        )
        if online:
            # 会话已经就绪。模型仅通过策略代理使用工具，浏览器只读。
            from roz.settings import model_config
            from roz.runtime.transport import start_thread

            thread = start_thread(server)
            status = "policy_error"
            try:
                result = runtime.interface.control.run_session(
                    runtime.records.root, model_config=model_config()
                )
                if result.get("status") != "completed" or not result.get("agent_finished"):
                    raise RuntimeError("在线策略未正常结束，请检查运行记录")
                status = "completed"
            finally:
                server.shutdown()
                thread.join()
        else:
            server.serve_forever()
            if runtime.sealed:
                status = "completed"
    finally:
        runtime.request_stop()
        if server is not None:
            server.server_close()
        runtime.backend.close()
        runtime.finish(status)


if __name__ == "__main__":
    main()
